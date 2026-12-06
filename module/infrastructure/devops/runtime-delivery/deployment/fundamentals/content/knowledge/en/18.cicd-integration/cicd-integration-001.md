# Distinguishing Continuous Integration, Continuous Delivery, and Continuous Deployment

CI/CD is often used as an umbrella term for software build and release automation. However, **Continuous Integration**, **Continuous Delivery**, and **Continuous Deployment** describe three distinct levels of practice. Conflating them can cause a team to design a pipeline missing verification steps, mistakenly assume every build must automatically go to production, or believe that having a deploy button already achieves Continuous Delivery.

The three practices build upon one another. Continuous Integration ensures source code changes are checked early and frequently. Continuous Delivery brings every change that meets quality standards into a releasable state. Continuous Deployment takes one step further: every change that passes automated conditions is promoted to production without requiring human approval for each release.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, CI/CD connects artifact creation with configuration, target environments, pre-deployment checks, rollout, and post-release verification. The goal is to establish a change flow that provides fast feedback, maintains traceability, and enforces appropriate risk controls.

## 1. Continuous Integration

Continuous Integration (CI) is the practice of frequently integrating source code changes into a shared branch while automatically building and testing to detect integration issues early.

Instead of keeping a separate development branch for a long time and merging a large batch of changes at once, team members integrate smaller pieces more often. Each change is checked by a pipeline to catch compilation errors, failing tests, quality rule violations, or security issues before becoming part of a release.

A typical CI workflow includes:

- Source code management in Git or an equivalent system.
- Pull requests/merge requests or a review mechanism prior to merging.
- Automated builds on commit or pull request.
- Unit tests and fast checks.
- Static analysis, linting, and formatting checks.
- Dependency, license, and vulnerability checks against policy.
- Creating an artifact traceable to the source commit.
- Reporting results back to the source repository to decide whether merging is allowed.

### Goals of CI

CI focuses on reducing the time from making a change to knowing whether that change can integrate cleanly. A good CI pipeline helps:

1. Detect conflicts and integration errors while the scope of change is still small.
2. Keep the main branch in a buildable state.
3. Clarify which commit introduced an error.
4. Reduce bug-fixing costs through early detection.
5. Produce artifacts and test evidence usable in subsequent stages.

CI does not automatically imply production deployment. A team may practice CI well yet still package and deploy manually; in that case, they have only automated the integration part.

### Supporting CI practices

- Integrate small changes frequently.
- Keep the main branch always buildable.
- Use short-lived branches or trunk-based development.
- Automate tests and keep results fast enough for developers to receive prompt feedback.
- Do not merge when required checks fail.
- Fix flaky tests instead of repeatedly ignoring them.
- Avoid making the pipeline depend on personal machines or undocumented manual steps.

## 2. Continuous Delivery

Continuous Delivery is the practice of keeping software in a **releasable state at any time**. After passing the automated pipeline, each change is built, tested, packaged, and promoted through the necessary environments so the team can release it with an intentional decision.

The core point is that the process of bringing software to a releasable state is automated and repeatable. Production deployment may still require a human approval step or business decision.

A Continuous Delivery pipeline typically:

- Builds the artifact once from a defined source revision.
- Runs tests, scans, and policy checks.
- Stores the immutable artifact along with its digest, provenance, and check results.
- Deploys that artifact to a test/staging environment.
- Runs integration checks, smoke tests, and configuration verification.
- Prepares the release manifest and evidence.
- Waits for production approval or release conditions if required by policy.
- Enables production deployment via a controlled, audited action with recovery capability.

### "Releasable" matters more than "released"

In Continuous Delivery, every compliant change can be released without extra manual engineering work to repackage it. The team can still choose when to release based on business schedules, customer support readiness, risk level, or coordination with other systems.

For example, a version of the orders API has passed tests and staging. The artifact has a fixed digest, production configuration has been validated, and the release manifest is ready. The team may wait for an approved change window before deploying to production. Waiting for this decision does not negate Continuous Delivery as long as the rest of the process is automated and the software remains in a releasable state.

## 3. Continuous Deployment

Continuous Deployment is the practice of automatically promoting every change that passes the entire pipeline and all policy gates into production without requiring human approval for each deployment.

This is a higher level of automation than Continuous Delivery. When a commit is integrated, the pipeline builds, tests, evaluates risk, and deploys through the defined stages. If all conditions pass, the change is automatically deployed to production. If any condition fails, the pipeline stops or executes predefined handling.

Continuous Deployment does not mean abandoning control. It shifts control from manual per-release approvals to pre-designed automated checks, policies, observability, and recovery mechanisms.

An organization should adopt Continuous Deployment only when it has sufficient capability:

- Reliable automated tests with fast enough feedback.
- Immutable artifacts with provenance and verification.
- Consistently managed environments and configurations.
- Sufficient health checks, metrics, logs, and traces to detect failures.
- Bounded rollouts, such as canary or progressive delivery.
- Tested stop, rollback, or roll-forward mechanisms.
- Database migrations and contract changes compatible with running versions.
- Protected deployment permissions, secrets, and pipeline identities.
- Alerting and designated responders when the system behaves abnormally.

### Not every change must enable a feature immediately

Continuous Deployment is about automatically deploying code that meets the criteria. Whether a feature is visible or enabled for all users can be controlled separately via feature flags, targeting, or progressive delivery.

For example, `checkout-v2` code can be deployed automatically to production while its feature flag remains OFF. The team can enable it for internal users first, then expand gradually according to guardrails. Thus, automated deployment does not force a feature release to all users at the same time.

## 4. Comparing the three practices

| Aspect | Continuous Integration | Continuous Delivery | Continuous Deployment |
| --- | --- | --- | --- |
| Primary focus | Integrating changes frequently | Always keeping software releasable | Automatically deploying compliant changes to production |
| Automated build and test | Yes | Yes | Yes |
| Traceable artifact | Recommended | Mandatory in a reliable workflow | Mandatory in a reliable workflow |
| Test environment deployment | Optional | Usually automated | Automated |
| Production release | May not be automated | May require manual approval or decision | Automatic when all gates pass |
| Human decision per production release | Possible | Possible | Not required for routine changes |
| Testing and observability requirements | Early detection of integration errors | Proving the artifact is ready to release | Automatic/fast detection and handling of production failures |
| Automation level | Focused on source integration | From commit to releasable state | From commit through production deployment |

As a quick summary:

- CI answers: **Does this change integrate, build, and pass tests?**
- Continuous Delivery answers: **Is this change ready to be released?**
- Continuous Deployment answers: **Has this change met all conditions to go to production automatically?**

## 5. One pipeline can support all three levels of practice

The three practices do not necessarily require three separate pipeline systems. They can share a common technical flow while differing in their endpoint and how production decisions are handled.

~~~mermaid
flowchart TD
    A["Commit / Pull request"] --> B["Build and unit tests"]
    B --> C["Static analysis and security checks"]
    C --> D["Create immutable artifact"]
    D --> E["Integration / contract tests"]
    E --> F["Deploy test / staging"]
    F --> G["Smoke tests and environment checks"]
    G --> H["Release candidate ready"]
    H --> I{"Release policy"}
    I -- "Continuous Delivery" --> J["Wait for approval / release decision"]
    J --> K["Deploy production"]
    I -- "Continuous Deployment" --> K
    K --> L["Post-deployment verification"]
    L --> M{"Guardrails met?"}
    M -- "Yes" --> N["Complete release"]
    M -- "No" --> O["Stop rollout / rollback / roll-forward"]
~~~

At the CI level, the pipeline can stop after building and passing the required integration tests. At the Continuous Delivery level, the pipeline continues promoting the artifact through staging and holds it ready pending a release decision. At the Continuous Deployment level, production deployment is triggered automatically once all mandatory conditions pass.

Do not interpret this diagram as requiring every system to have the exact same stages. Steps depend on application type, risk, and architecture. What matters is clearly defining the inputs, outputs, and responsibilities of each gate.

## 6. Build once, promote the same artifact

A core principle of Continuous Delivery and Continuous Deployment is to build the artifact once from a defined source revision, then promote that same artifact across environments.

For example:

~~~text
Source commit: a91c72e...
Artifact: registry.example.com/orders-api
Digest: sha256:4d3f...full-digest

Development  -> digest sha256:4d3f...
Staging      -> digest sha256:4d3f...
Production   -> digest sha256:4d3f...
~~~

If rebuilt separately for production, dependencies, toolchains, build timestamps, or build arguments can change. The production artifact is then no longer the exact artifact tested in staging.

An artifact should include:

- An immutable digest or checksum.
- Source commit and build run ID.
- Builder/toolchain and dependency metadata.
- Test reports and security scan results.
- SBOM or component information when required by policy.
- Signature or provenance if supported by the system.

Configuration typically varies by environment, but it must be versioned and linked to the release record. Secrets are supplied through a secret management system; never embed secrets into images or artifacts.

## 7. Quality gates in CI/CD

A quality gate is a condition a change must satisfy before advancing. Gates should be defined based on risk and the purpose of each step, not as a formalistic checklist.

### Source-stage gates

- Code review or merge policy.
- Unit tests.
- Linting and static analysis.
- Dependency and license checks.
- Detection of accidentally committed secrets.
- Architecture rule or coding standard checks.

### Artifact-stage gates

- Successful build and durable artifact storage.
- Recorded digest.
- Image/package scanning and vulnerability evaluation against policy.
- Signature, provenance, or build source verification.
- Artifact linked to source commit and pipeline run.

### Environment-stage gates

- Valid configuration schema matching the target.
- Existing secret references accessible by the workload.
- Compatible runtime, architecture, dependencies, and resource limits.
- Passing integration tests and contract tests.
- Properly ordered and compatible database migrations.

### Post-deployment gates

- Workload readiness achieved and rollout completed.
- Health endpoints responding properly.
- Smoke tests passing via real access paths.
- Error rate, latency, and business metrics within thresholds.
- Actual release ID matching the approved artifact and configuration.

Gates should return structured, traceable, and explainable results. If a gate cannot run because a check system is unavailable, policy must specify whether that results in Blocked or allows proceeding; never automatically treat "unable to check" as "passed."

## 8. Continuous Delivery and production approval

Manual approval can be a legitimate part of Continuous Delivery. It is commonly needed when:

- A release has major business or regulatory impact.
- Timing must be coordinated with customers or partners.
- Changes affect data or schemas that are difficult to reverse.
- Maintenance windows or operational constraints apply.
- Organizational policy requires separation of duties.

The key is automating the technical work before and after the approval point. Approvers should review the release manifest, artifact digest, test results, scan results, config revision, target, and rollback plan rather than manually re-running build/deploy commands.

An approval record should store:

- Release ID and artifact digest.
- Target environment, scope, and planned time.
- Approving individual or group.
- Rationale and change/ticket ID.
- Decision timestamp and status.
- Approved conditions or constraints.

If the artifact, configuration, or target changes after approval, it must be re-evaluated. An approval for one digest must not be reused for another artifact.

## 9. Continuous Deployment and required reliability

When production deployment happens automatically, the system must detect failures fast enough and limit blast radius before issues spread.

Essential mechanisms include:

- **Progressive rollout:** deploying in cohorts or gradually increasing traffic percentage.
- **Health probes:** startup, liveness, and readiness probes accurately reflecting state.
- **Automated verification:** smoke tests and safe synthetic transactions.
- **Observability:** metrics, logs, traces, and release metadata correlated to the version.
- **Automated stop:** halting rollout when error or latency thresholds are exceeded.
- **Recovery:** rollback or roll-forward following a tested runbook.
- **Backward compatibility:** old and new versions able to coexist during the transition period.

Automated deployment does not mean automatically bypassing risk controls. Changes with destructive impact or lacking reliable verification may require a separate approval workflow even when routine changes are continuously deployed.

## 10. Decoupling deployment from release with feature flags

Feature flags allow new code to be deployed without turning it on for users yet. This mechanism is especially useful when automating deployments while releasing features in stages.

For example:

1. CI builds and tests the `checkout-v2` code.
2. The pipeline creates the artifact and deploys it to production.
3. The `checkout-v2` feature flag defaults to OFF.
4. The team enables it for internal employees.
5. Error rates, latency, and payment outcomes are monitored.
6. Rollout expands gradually to a subset of users.
7. If guardrails fail, the flag is turned off to stop the new behavior.
8. Once the feature stabilizes, the flag and legacy code are removed as planned.

Flags do not replace authorization. The backend must still enforce permissions on every request. Turning off a flag also does not automatically revert data or side effects already written; separate handling is needed if the new code wrote data or emitted messages.

## 11. Managing database migrations and version compatibility

Continuous Deployment increases the likelihood that multiple application versions coexist during a rollout. Therefore, database schemas and message contracts must remain compatible with both old and new versions during the transition window.

A common strategy is expand–migrate–contract:

1. **Expand:** add new fields or structures in a way that old code continues working.
2. **Migrate:** transition data and consumers to the new structure.
3. **Verify:** confirm no reads or writes remain on the old structure.
4. **Contract:** remove the old structure once evidence and approval are obtained.

Do not bundle destructive schema changes into the same application deployment step if the old version still depends on that schema. Pipelines should separate migration, compatibility verification, and removal into traceable steps.

## 12. Securing the pipeline and deployment permissions

Pipelines have access to source code, registries, cloud accounts, clusters, and secrets. If a pipeline identity has overly broad permissions or credentials leak, an attacker could use them to alter production.

Principles to apply:

- Use separate identities per environment and task.
- Prefer short-lived credentials or workload identity/federation.
- Scope permissions by service, namespace, account, and action.
- Never store secrets in repositories, images, logs, or artifacts.
- Separate build permissions from production deploy permissions where appropriate.
- Protect pipeline definitions and runners from unauthorized modification.
- Verify artifact source, digest, signature, and provenance.
- Audit deployments and policy changes.
- Never allow untrusted pull requests to access production secrets.

A secure pipeline must verify not only the code, but also the pipeline trigger source, dependencies, artifacts, and the identity performing each action.

## 13. Example pipeline structure

The following YAML snippet is pseudo-configuration illustrating stages and conditions. Actual syntax depends on the CI/CD platform:

~~~yaml
pipeline:
  trigger:
    on:
      - pull_request
      - merge_to_main

  stages:
    - id: ci
      steps:
        - build
        - unit_tests
        - static_analysis
        - dependency_scan

    - id: package
      dependsOn: ci
      steps:
        - create_immutable_artifact
        - calculate_digest
        - generate_provenance
        - publish_artifact

    - id: verify
      dependsOn: package
      steps:
        - integration_tests
        - contract_tests
        - security_policy

    - id: staging
      dependsOn: verify
      steps:
        - deploy_same_digest
        - verify_configuration
        - smoke_tests

    - id: production
      dependsOn: staging
      gate:
        mode: approval_or_automatic_policy
      steps:
        - deploy_same_digest
        - progressive_rollout
        - post_deployment_verification
~~~

In Continuous Delivery, the production gate may wait for approval. In Continuous Deployment, the gate decides automatically based on policy and check results. Both still use the same verified artifact digest.

## 14. Example: the same change across three levels of practice

A developer changes shipping fee calculation logic in the orders API.

### CI only

The developer opens a pull request. The pipeline builds and runs unit tests. After review and merge, the main branch remains buildable. However, packaging and deploying to staging/production may still be done manually.

### With Continuous Delivery

After merging, the pipeline automatically builds an immutable artifact, runs tests and scans, deploys to staging, runs smoke tests, and generates a release manifest. The artifact is ready for production release. A release operator waits for approval according to the change window and chooses to deploy the exact tested digest.

### With Continuous Deployment

The pipeline automatically executes the same steps, then deploys to production once all gates pass. A canary receives a small share of traffic. The system monitors error rate, latency, and fee calculation outcomes. If thresholds are breached, the pipeline stops the rollout and triggers the defined recovery process; if metrics pass, it expands traffic.

The difference lies in the level of automation for the production decision. Artifact quality, traceability, and post-deployment verification are required in both CD practices.

## 15. Measuring CI/CD effectiveness

Do not evaluate CI/CD solely by the number of automated jobs or pipeline stages. Measure feedback speed, change quality, and recovery capability.

Commonly used metrics include:

- **Deployment frequency:** how often production deployments occur.
- **Lead time for changes:** time from when a change is committed or accepted to when it runs in production, per the organization's consistent definition.
- **Change failure rate:** percentage of deployments causing an incident or requiring remediation/rollback.
- **Time to restore service:** time to recover service after a change-induced incident.
- **Build duration:** time spent building and checking.
- **Feedback time:** time until the developer receives pipeline results.
- **Flaky test rate:** rate of unstable tests, which undermines gate trustworthiness.
- **Pipeline success rate:** rate of runs completing over a period, distinguishing code failures from pipeline infrastructure failures.

Increasing deployment frequency is not an isolated goal. If frequency rises while change failure rate and recovery time also increase, the system has not improved overall. Metrics should be viewed together and analyzed by service, change type, and environment.

## 16. Common mistakes

**Calling every pipeline CI/CD:** a pipeline that only builds and runs unit tests covers only part of CI; it does not prove the software is always releasable.

**Equating Continuous Delivery with Continuous Deployment:** Continuous Delivery may wait for a production decision; Continuous Deployment deploys automatically when conditions pass.

**Rebuilding in each environment:** the production artifact may differ from the tested artifact. Build once and promote the same digest.

**Treating approval as the entire release process:** approval is just one gate. Building, testing, configuration, deployment, and verification still need automation.

**Auto-deploying when tests are unreliable:** flaky tests or insufficient test coverage can let bugs reach production. Improve gate quality before increasing automation.

**Skipping post-deployment verification:** a successful deploy command does not prove users are reaching the right version. Health checks, smoke tests, and telemetry are needed.

**Using feature flags instead of authorization:** hiding UI elements does not protect APIs. The backend must still enforce permissions.

**Ignoring database compatibility:** old and new versions can run concurrently during a rollout. Migrations must be phased for compatibility.

**Giving pipelines overly broad production permissions:** leaked credentials can cause major impact. Use least privilege, separate identities, and auditing.

**Measuring success solely by deploy count:** track lead time, change failure rate, and time to restore alongside frequency.

## 17. Checklist for choosing and implementing CI/CD

- [ ] Clearly distinguish the goals of CI, Continuous Delivery, and Continuous Deployment.
- [ ] Code changes are integrated frequently with automated builds and tests.
- [ ] The main branch is protected with appropriate reviews and quality gates.
- [ ] Artifacts include digests, source revisions, and build provenance.
- [ ] The same artifact is promoted across environments.
- [ ] Configurations are versioned; secrets are managed separately.
- [ ] The pipeline checks compatibility, security, and policy before production.
- [ ] Continuous Delivery has clear release decisions/approvals when required.
- [ ] Continuous Deployment promotes to production automatically only when automated gates are sufficiently reliable.
- [ ] Rollouts include health checks, canary/progressive delivery, and guardrails.
- [ ] Database migrations are compatible with running old and new versions.
- [ ] Post-deployment verification and release records are in place.
- [ ] A tested rollback or roll-forward plan exists.
- [ ] Pipeline identities and runners are protected under least privilege.
- [ ] Metrics reflect speed, quality, and recovery capability.

## Conclusion

Continuous Integration focuses on integrating changes frequently and checking them early. Continuous Delivery automatically brings changes to a releasable state, while production decisions may still require approval. Continuous Deployment automatically deploys every change meeting defined criteria to production. All three rely on immutable artifacts, trustworthy tests, controlled configuration, and traceability. When combined with quality gates, progressive rollouts, post-deployment observability, and recovery mechanisms, CI/CD enables faster software delivery while keeping risk under control.
