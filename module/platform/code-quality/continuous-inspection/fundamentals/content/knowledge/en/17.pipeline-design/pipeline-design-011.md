# Separating the Code Quality Gate from Other Release Conditions

Within a CI/CD pipeline, multiple conditions govern whether a change can be merged or a version can be released. A Code Quality Gate evaluates code analysis results against policies such as new findings, coverage, duplication, complexity, and architectural rules. Release conditions evaluate a broader scope: builds and tests, security, dependencies, configuration, data, approvals, deployability, and operational readiness.

The two sets of conditions are related yet answer different questions. A passing Code Quality Gate does not prove an application is ready to release; a failing release check does not necessarily mean the code violates quality rules. Collapsing every condition into a single status makes it hard to tell which step failed, who owns it, and what needs fixing. Good design gives each decision its own scope, evidence source, owner, and status, then aggregates them at the appropriate merge or release point.

## 1. Two Types of Gates Answering Two Different Questions

**Code Quality Gate** answers: "Do the code analysis results comply with the quality policy for this scope?" It typically relies on scanners, rules, quality profiles, and metrics.

**Release gate / release conditions** answer: "Does this version or change satisfy all requirements to release safely and compliantly?" It aggregates diverse technical, operational, and business evidence.

| Aspect | Code Quality Gate | Release Conditions / Release Gate |
|---|---|---|
| Goal | Control structural code quality and code characteristics | Confirm version eligibility for release/deployment |
| Scope | New code, modules, or entire analyzed project | Artifacts, application, config, data, environment, and release process |
| Evidence | Static analysis findings, coverage, duplication, complexity, architecture rules | Builds/tests, security scans, dependency/license checks, artifact provenance, migrations, approvals, operational readiness |
| Typical Timing | Commit, PR, main branch, scheduled analysis | Before merging to release branch, before release, or before deploy |
| Primary Owner | Code owners, quality profile maintainers, engineering team | Release owner, service owner, platform/operations, security, or business approver per condition |
| Outcome | Code meets/fails defined quality policy | Version meets/fails overall release policy |
| Failure Examples | New critical issue; new-code coverage below threshold | Unrehearsed migration; invalid artifact signature; missing required approval |

The Code Quality Gate can serve as a mandatory condition inside the release gate, yet it does not replace other conditions. Conversely, a release approval should never mask a failed Code Quality Gate when policy requires code compliance.

## 2. Conditions Belonging to the Code Quality Gate

A Quality Gate must check clearly defined metrics and findings bound to a specific analysis scope.

### Findings and Rules

- New issues by severity or finding type.
- Violations of mandatory rules in the quality profile.
- Security findings detected by static analysis, if within profile scope.
- Automatically verified architecture or dependency-direction violations.
- New findings relative to a baseline, distinguished from legacy issues.

### Quality Metrics

- Line or branch coverage on new code.
- Duplication on new code or selected scope.
- Complexity per function, method, or module, per scanner definition.
- Maintainability metrics or remediation estimates if used by project policy.

### Analysis Completeness

The Quality Gate also needs to know whether data is sufficient to evaluate: did the scanner succeed, were reports ingested, is the baseline valid, and are results tied to the right commit? Missing reports do not equate to passing metrics. Statuses should distinguish `Passed`, `Failed`, `Pending`, `Not evaluated`, and `Error` as supported by the platform.

These conditions can run on PRs for early feedback, then rerun on the main branch to monitor project-wide state. Every run must record commit, baseline, scanner version, profile version, and gate version.

## 3. Release Conditions Outside the Code Quality Gate

A version can satisfy all code metrics yet still be unready for release. Release conditions commonly cover aspects a code scanner cannot fully verify.

### Builds and System Testing

- Release artifact builds cleanly from the exact commit and release config.
- Required unit, integration, contract, end-to-end, or regression suites pass.
- Performance, load, resilience, or compatibility tests meet service criteria.
- Smoke tests pass on staging or an equivalent environment.

Some tests run inside the same PR pipeline, yet test suite outcomes remain independent checks. Never infer that tests passed solely because the Quality Gate passed.

### Security and Dependencies

- Dependency vulnerability scans and library version policies.
- Container/image scans, infrastructure-as-code scans, or secret scans.
- Threat reviews, security testing, or risk assessments for sensitive changes.
- Remediation decisions for critical vulnerabilities, or approved time-bound exceptions.

Static code analysis can uncover some security issues and include them in the Code Quality Gate. Release policies often evaluate broader surfaces—such as vulnerabilities in container images, runtime configuration, or deployed dependencies. Clearly identify each finding source and avoid double-counting the same finding in aggregated reports.

### Artifacts and Release Provenance

- Artifacts built from the expected commit/tag.
- Valid artifact digests, signatures, and provenance per policy.
- SBOM or component inventory generated if required.
- Artifacts stored in the right registry and unmodified post-verification.
- Consistent versions, tags, and release notes.

### Data, Configuration, and Compatibility

- Database migrations reviewed, rehearsed on representative data, and equipped with rollback or forward-fix plans.
- Environment configurations, secret references, and feature flags verified.
- API/message/schema compatibility verified against consumers and running versions.
- Phased rollout, canary, or blue-green deployment plans prepared when needed.

### Operations and Business Readiness

- Monitoring, alerts, dashboards, and runbooks ready.
- Relevant SLOs or operational criteria unviolated by the release plan.
- On-call staff and incident owners assigned for high-risk releases.
- Business, compliance, or scheduled change approvals completed where required by policy.
- Communication, customer support, or data transition plans prepared if needed.

Not every project needs every condition listed above. Select release conditions based on architecture, risk level, regulations, and change type; avoid building a long checklist lacking clear owners or concrete evidence.

## 4. Why Separate Statuses?

If a pipeline emits only one status `quality-check: failed`, developers cannot tell whether the error came from the scanner, tests, dependencies, or approvals. A single rolled-up status cannot guide root-cause investigation or measure remediation time.

Separating statuses enables you to:

- Pinpoint the exact failing condition and responsible owner.
- Distinguish code quality failures from build, test, or infrastructure errors.
- Prevent a pass in one category from masking a failure in another.
- Apply different timing and enforcement levels to PRs, releases, and deployments.
- Track trends per check type and spot pipeline bottlenecks.
- Manage scoped exceptions without loosening global policy.

For example, a PR might show Code Quality Gate `Passed` and unit tests `Passed`, yet integration tests `Failed`. Here, code satisfies static quality policies, but integrated behavior is unverified. The PR must not merge if integration checks are required.

In another case, all technical checks pass while the release awaits mandatory business approval. That is a pending release condition, not a code quality failure.

## 5. Pipeline Model with Independent Gates

A pipeline can execute independent or parallel jobs after checkout and build. Each job publishes its own status. Aggregation points inspect mandatory conditions for the corresponding action.

```mermaid
flowchart TD
    A[Commit / Pull Request] --> B[Checkout exact commit and baseline]
    B --> C[Build]
    C --> D[Unit and component tests]
    C --> E[Static code analysis]
    C --> F[Dependency / secret / container scans]
    D --> G[Integration and contract tests]
    E --> H[Code Quality Gate]
    F --> I[Security and dependency policy]
    G --> J[PR merge policy]
    H --> J
    I --> J
    J --> K{Required checks pass?}
    K -- No --> L[Block merge and display failing checks]
    K -- Yes --> M[Merge / build release candidate]
    M --> N[Artifact provenance and release tests]
    N --> O[Migration, config, and operational readiness]
    O --> P[Approvals / Release Gate]
    P --> Q{Release conditions pass?}
    Q -- No --> R[Block release/deploy; handle specific condition]
    Q -- Yes --> S[Release / deploy]
    S --> T[Smoke tests and post-deploy monitoring]
```

This diagram is a reference model. In real systems, dependency scans or tests may run before or after builds; some release conditions may be verified manually or in external systems. What matters is binding each result to the exact artifact, commit, environment, and timestamp.

## 6. Decisions at Each Stage of the Change Lifecycle

The same set of conditions does not need to run at every step. Choose gates matching the decision the pipeline is about to make.

| Stage | Code Quality Gate | Other Common Conditions | Key Decision |
|---|---|---|---|
| Local / pre-commit | Lint, fast rules, targeted tests | Formatter, local secret checks | Early feedback for the developer |
| Pull request | New findings, new-code coverage/duplication/complexity | Build, unit tests, integration tests, dependency/security scan | Is it eligible to merge? |
| Main branch | Project-wide metrics, new post-merge findings | Broad tests, artifact build, scheduled scans | Is the main branch in an acceptable state? |
| Release candidate | Code analysis on release commit/tag | Regression, performance, security, SBOM, migration rehearsal | Does the version have sufficient release evidence? |
| Pre-deploy | Usually reuses Code Quality Gate bound to artifact/commit | Approvals, config, capacity, rollout plan, maintenance window | Is deployment to the target environment permitted? |
| Post-deploy | May re-analyze or verify findings if needed | Smoke tests, health checks, SLOs, alerts, and rollback triggers | Is the deployment operating stably? |

Code Quality Gates on PRs typically guard new code. Release conditions can apply across entire artifacts or environments. If source commits stay identical yet artifacts are repackaged with different dependencies or configs, release checks must verify the actual artifact rather than relying solely on stale PR status.

## 7. Creating Aggregated Statuses Without Losing Detail

A pipeline may expose an aggregated status like `merge-ready` or `release-ready`, provided it is derived from independent checks and retains per-check detail.

For example, a merge policy might require:

- Build passed.
- Mandatory unit and integration tests passed.
- Code Quality Gate passed.
- Security/dependency policy passed or holds a valid exception.
- Required reviews approved.

A release policy might additionally require:

- Valid artifact digest/provenance.
- Release regression suite passed.
- Migration and configuration verified.
- Operational readiness and approvals completed.

Aggregated status must never replace underlying statuses. When `release-ready` fails, the UI must show which condition failed, latest outcome, execution timestamp, and owner.

### Statuses to Distinguish

| Status | Meaning | Typical Action |
|---|---|---|
| Passed | Check ran and all required conditions passed | May evaluate other checks |
| Failed | Check finished, yet one or more conditions failed | Inspect findings, metrics, or evidence and fix |
| Pending / Running | Check has not completed | Wait for results on exact commit/artifact |
| Not evaluated | Check did not run or lacked required data | Identify why skipped; enforce policy for required checks |
| Error | Tool/infrastructure failed to perform check | Investigate job, connectivity, permissions, or parser |
| Waived / Exception approved | Condition failed, yet an approved exception exists | Preserve original outcome and record exception decision separately |

Never treat `Not evaluated` or `Error` as `Passed`. For mandatory checks, organizations can enforce fail-closed behavior. For informational checks, display unknown and clearly mark them non-blocking.

## 8. Avoiding Policy Duplication Across Gates

A single finding can surface across multiple tools or policies. For instance, a dependency vulnerability may be reported by an SCA scanner, container scanner, and release policy. If each creates a standalone condition without shared identity, dashboards may triple-count it or yield conflicting decisions.

To reduce duplication:

- Designate an authoritative source for each finding or artifact type.
- Record finding ID, package/version, CVE/advisory, image digest, or asset identity for correlation.
- Separate detection from risk-acceptance decisions.
- Code Quality Gate can check static analysis findings; dependency/release policies check deployed components and environment exploitability.
- If the same issue feeds multiple gates, share one result with provenance rather than creating unlinked independent records.
- Avoid repeating the exact same condition in both merge and release gates without reason; if re-checking at release, document differences in artifact or timing.

Certain security issues warrant blocking at multiple stages because risk evolves with artifact packaging and target environment. This makes sense when each check verifies a distinct angle—for example, static analysis inspects source data flows; container scans inspect packaged images; release assessments evaluate reachability and exposure in the target environment.

## 9. Ownership: Who Is Responsible for Each Condition?

Every check needs an owner able to explain outcomes and guide remediation. Never create an omnibus gate where nobody owns individual parts.

| Condition Group | Typical Owner | Required Evidence |
|---|---|---|
| Code Quality Gate | Code owner / quality maintainer | Findings, rules, metrics, baseline, and remediation guidance |
| Build and tests | Development team / test owner | Build logs, test reports, coverage artifacts |
| Dependencies and security | Security/platform owner | Advisories, packages/images, reachability, exceptions, and mitigations |
| Artifact provenance | Build/release engineering | Commits, digests, signatures, provenance, and SBOM if applicable |
| Migrations and configuration | Service owner / database owner | Migration plan, rehearsal results, config validation |
| Operational readiness | SRE / operations / service owner | Dashboards, alerts, runbooks, SLOs, and rollback plans |
| Business/compliance approval | Designated approver | Approval records and scope of consent |

Owners do not necessarily fix defects personally. They explain policy, verify evidence, and coordinate resolution. In small teams, one person may wear multiple hats, yet accountability for each condition must remain explicit.

## 10. Exceptions Must Be Scoped to the Right Gate and Risk

When a check fails, valid reasons may exist to accept risk in a specific context. Exceptions must be recorded separately with:

- Failing check ID and condition.
- Applicable commit, artifact, release, or environment.
- Justification, evidence, and residual risk.
- Mitigating controls.
- Approver and owner.
- Expiration date or invalidation condition.
- Remediation plan if the exception is temporary.

Never use a release exception to alter the global Code Quality Gate. Never lower project-wide coverage thresholds just to unblock a single PR. For false positives, verify and triage findings through the proper workflow. For missing data, fix the pipeline or mark the check unevaluated.

A `Waived` status should never appear as an untracked `Passed`. Viewers need to see that the original condition failed and who approved the exception.

## 11. Example: Quality Gate Passed, Yet Release Not Ready

A payment service release yields the following outcomes:

| Check | Result | Interpretation |
|---|---|---|
| Code Quality Gate | Passed | Zero new blocking issues; new-code coverage meets threshold |
| Unit tests | Passed | Mandatory unit tests passed |
| Integration tests | Passed | Database and provider sandbox interactions passed |
| Dependency policy | Passed | Zero dependency findings violating current policy |
| Artifact provenance | Passed | Artifact built from expected commit and digest recorded |
| Database migration rehearsal | Failed | Migration risks locking table longer than allowed window |
| Operational readiness | Pending | Dashboards and alerts for new transaction metrics unverified |
| Release approval | Pending | Service owner has not approved rollout plan |

Here, the Code Quality Gate passed while the release gate has not. The team must optimize the migration, verify monitoring, and secure approval before releasing. No code rewrite for quality rules is needed just because the release gate is blocking; address the exact failing conditions.

Conversely, if the Code Quality Gate failed due to a new critical issue, holding a release approval does not automatically make the code compliant. Policy must define whether exceptions are permitted, who can grant them, and which risks are acceptable.

## 12. Example: Separate PR and Release Policies

A conceptual configuration can express distinct checks as follows:

```yaml
merge_policy:
  required_checks:
    - build
    - unit_tests
    - integration_tests
    - code_quality_gate
    - dependency_policy

release_policy:
  required_checks:
    - release_regression_suite
    - artifact_provenance
    - migration_rehearsal
    - configuration_validation
    - operational_readiness
    - release_approval
```

This is a policy organization example, not a standard schema for any CI provider. Check names and required-status bindings depend on the platform. Actual configs must ensure statuses bind to the exact commit or artifact and never reuse stale results for a new version.

## 13. Common Mistakes When Merging Gates

1. **One boolean for everything:** unable to tell whether failure stems from code quality, tests, security, or release approvals.
2. **Treating Quality Gate pass as release readiness:** ignoring migrations, artifacts, configs, and operational readiness.
3. **Using release approval to mask Quality Gate failures:** turning business sign-off into a bypass for quality policy.
4. **Double-counting findings:** identical dependency issues surfaced by multiple scanners without shared identity.
5. **Missing ownership:** checks fail with nobody responsible for resolution.
6. **Using stale statuses:** applying a previous commit's or different artifact's gate to the current release.
7. **Treating Error/Unknown as Passed:** letting pipelines advance despite missing evidence.
8. **Unbounded exceptions:** temporary risk acceptances silently becoming permanent policy.
9. **Running every check at every stage:** slowing pipelines without meaningfully improving timely detection.
10. **Omitting provenance:** unable to trace which commit, scanner, profile, and artifact backed a release decision.

## 14. Pipeline Design Checklist

- [ ] Code Quality Gate has a distinct, explicit scope and conditions.
- [ ] Release conditions are listed by risk type and release action.
- [ ] Every check has an owner, data source, and Passed/Failed/Unknown criteria.
- [ ] Results bind to the exact commit, baseline, artifact digest, and environment.
- [ ] Required merge checks differ from release approval conditions when goals differ.
- [ ] Tests, security, dependencies, artifacts, migrations, configuration, and operational readiness have clear ownership.
- [ ] Duplicate findings across scanners are correlated to avoid double-counting.
- [ ] Exceptions specify scope, justification, approver, mitigations, and expiration.
- [ ] Error/Not evaluated states never automatically convert to Passed.
- [ ] Dashboards retain per-check status alongside aggregated status.
- [ ] Pipelines rerun required checks whenever commits or artifacts change.
- [ ] Decision history is traceable by configuration version and evidence.

## 15. Practical Principles

- Use the Code Quality Gate to govern findings and code quality metrics within analysis scope.
- Use release conditions to verify builds, tests, security, artifacts, migrations, configs, operations, and approvals.
- You may roll checks up into `merge-ready` or `release-ready`, while keeping underlying per-check results intact.
- Never infer release readiness from a passing Code Quality Gate.
- Never use release approvals or exceptions to silently alter code quality policy.
- Bind every result to the exact commit, baseline, artifact, and environment.
- Distinguish Failed, Pending, Not evaluated, Error, and Waived.
- Assign owners to each condition group and provide concrete remediation paths.
- Avoid double-counting findings across scanners; share identities and provenance.
- Time check execution to match the decision at hand, keeping feedback fast and evidence complete.

The Code Quality Gate and release gate collaborate to safeguard distinct decisions across the software lifecycle. By keeping scopes, evidence, owners, and statuses separate, teams know precisely whether code meets quality standards, whether a version is ready for release, and where issues need fixing. This structure makes CI/CD transparent, diagnosable, and prevents success in one domain from concealing risk in another.
