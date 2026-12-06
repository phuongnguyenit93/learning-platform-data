# The role of deployment in the development and operations lifecycle

Software deployment is the process of bringing an application version along with its configuration and required components into a target environment so the application can run under real conditions. The target environment can be a test environment, staging, or production where users and other systems access the service.

Deployment is often viewed simply as the step after coding and testing. That view is incomplete: deployment is the bridge between software development work and service operations responsibility. A change creates value only when it is delivered to the right environment, operates stably, is observable, and has a remediation plan when incidents happen. Therefore, deployment participates throughout the development and operations lifecycle, from preparing artifacts to verifying post-release outcomes.

After this lesson, learners can explain where deployment fits in the software lifecycle, identify the components that must coordinate during deployment, distinguish deployment from feature release, and explain why health checks, traffic monitoring, and recovery plans are necessary.

## 1. Where does deployment sit in the software lifecycle?

A software development lifecycle typically consists of requirements analysis, design, development, building, testing, deployment, operations, and improvement. These activities link together in a continuous loop. Feedback from production can lead to new requirements, bug fixes, design changes, or operational adjustments.

| Stage | Primary output | Relationship to deployment |
|---|---|---|
| Analysis and design | Requirements, architecture, acceptance criteria | Identifies environmental conditions, dependencies, and risks to prepare for |
| Development | Source code and configuration changes | Produces the content to be packaged and pushed to environments |
| Build and test | A build that has passed verification checks | Provides initial evidence of the version's quality |
| Packaging | An artifact with a defined version | Creates a consistent input for deployments |
| Deployment | The version installed or started in the target environment | Connects the artifact with real configuration, infrastructure, data, and traffic |
| Verification and operations | Check results, metrics, and feedback | Confirms the service works properly; detects issues needing attention |
| Improvement | Bug fixes or next versions | Feeds operational feedback back into the development cycle |

Deployment can occur multiple times within one development cycle. A version may be deployed to a test environment, then to staging, and finally to production. Each environment tests a different set of conditions, but the process must maintain traceability so the team knows which version is running where.

This also explains why deployment is not a file-copy operation tacked onto the end of a project. It is a planned engineering activity with defined inputs, change controls, and verification criteria.

## 2. How does deployment connect development with operations?

The development team focuses on building features that meet requirements. The operations team focuses on keeping the service available, secure, performant, and recoverable when failures occur. These two goals meet during deployment.

**Delivering the right change to the right environment.** Once tested, source code must become an identifiable version. The deployment process binds that version to the target environment and corresponding configuration. As a result, teams can tell which change is running and correlate incidents with the deployed version.

**Transferring real runtime conditions.** An application consists of more than source code. It also depends on environment variables, credentials, databases, queues, external services, access permissions, networking, and compute resources. Deployment must connect these components in a controlled manner. Environment-specific configuration must be managed separately; secrets such as passwords and access keys must be supplied from a secret management mechanism rather than embedded directly in the artifact.

**Reducing risk when changing live services.** When updating production, users may be actively sending requests, transactions may be in flight, and multiple versions of a service may temporarily coexist. Rollout strategies, health checks, and traffic orchestration help limit the blast radius if the new version has defects.

**Feeding operational feedback back to development.** Logs, metrics, traces, alerts, and incident reports show how software behaves in reality. This information helps teams catch bugs that pre-deployment testing could not reproduce, spot performance degradation, and prioritize subsequent improvements.

With a clear deployment process, development and operations work from a single chain of evidence: what change was created, how it was tested, where it is running, and what happened after it went live.

## 3. Components a deployment must coordinate

A successful deployment depends on multiple interrelated components.

| Component | Role in deployment | Question to answer |
|---|---|---|
| Artifact | Built application package with a clear version or identifier | Which exact build is being deployed? |
| Configuration and secrets | Supplies environment-appropriate values and required access credentials | Is the application connecting to the right services with the right permissions? |
| Target environment | Provides servers or runtime platform, networking, storage, and resources | Does the environment meet the version's requirements? |
| Data and schema | Ensures the application is compatible with existing structures and data | Can the new and old versions operate together during the transition period? |
| Rollout and traffic | Determines how the new version is introduced to serve users | Can traffic be limited or shifted if an error is detected? |
| Checks and observability | Verifies functionality, health, performance, and anomalies | Is there sufficiently reliable evidence to continue the rollout? |
| Recovery | Returns the service to a safe operating state if deployment fails | Can we roll back or roll forward without losing data? |

Artifacts should be versioned and kept unchanged after build. A common practice is to build one artifact and deploy that exact artifact through each environment, rather than rebuilding a separate package per environment. This reduces unintended differences and preserves traceability of test results.

Configuration can vary by environment, but it must be managed under change control. For instance, the same application version can use the staging database address in staging and the production database address in production. Sensitive information should be fetched from a secret manager or equivalent mechanism at runtime.

Data changes must be treated as part of deployment. If a new version requires adding columns or altering database structures, schema updates can affect the currently running version. A safer approach is to expand the schema compatibly first, deploy an application able to work with both old and new structures, migrate data as needed, and only remove the old structure once no version depends on it. Not all data changes can be undone by rolling back source code.

## 4. Distinguishing deployment from feature release

Deployment and release often happen close together, yet describe two distinct actions.

| Concept | Meaning | Example |
|---|---|---|
| Deployment | Putting an application version or configuration into the target environment | Installing the new version on production while keeping the new feature turned off |
| Release | Making a feature or change available to users | Enabling the new feature for all users or a selected group |

Separating these two activities helps the team control when users encounter a feature. For example, a version can be deployed first with its feature flag disabled. Once service stability is verified, the team can turn the feature on for internal staff, a small user group, or all users.

Feature flags do not replace testing or the deployment process. They are a complementary mechanism for controlling feature visibility. Teams still need to track source code, configuration, flag states, and plans to retire flags when no longer needed.

## 5. How does a deployment workflow typically proceed?

A controlled workflow generally goes through the following steps:

1. **Prepare the change.** Identify the version, impact scope, dependencies, configuration updates, data changes, and success criteria. For production, designate who is responsible for monitoring and an appropriate recovery plan.
2. **Build and check.** Produce the artifact, run automated tests, and perform appropriate quality or security checks. Attach a version tag or digest so the artifact can be identified unambiguously.
3. **Deploy to a verification environment.** Bring the artifact into a test or staging environment and verify integration with configuration and dependent services. Important differences compared to production must be documented.
4. **Roll out to production using a rollout strategy.** Instances can be updated incrementally with rolling deployment, traffic switched between two environments with blue-green deployment, or the new version tested on a slice of traffic with canary deployment. Strategy selection depends on architecture, disruption tolerance, and risk level.
5. **Post-deployment verification.** Check application startup, health checks, critical business flows, logs, error rates, latency, and resource usage. A pipeline reporting success only indicates automated steps finished; teams still must verify the service actually behaves correctly.
6. **Continue rollout or recover.** If metrics and checks meet criteria, continue expanding traffic. If anomalies appear, halt the rollout, reduce or shift traffic, disable the relevant feature, roll back to a compatible version, or deploy a fix.

CI/CD helps automate build, test, packaging, deployment, and verification steps. Automation makes the process repeatable and reduces manual effort, but it does not automatically guarantee a change is safe. Quality still depends on appropriate tests, accurate configuration, clear rollout criteria, and post-deployment observability.

## 6. Example: deploying a promo code feature for an online store

Suppose a development team adds a promo code feature at the checkout step. This change spans the UI, pricing service, database, and order processing flow. Checking only that the application starts successfully is not enough to conclude the deployment is safe.

First, the team builds a versioned artifact after unit tests, integration tests, and checkout flow tests pass. That artifact is deployed to staging with staging configuration. The team verifies valid codes, expired codes, codes exceeding usage limits, and ineligible orders.

When moving to production, the team can deploy the new version while keeping the promo code feature flag disabled. After verifying service health, the team enables the feature for a small group of users or a limited percentage of traffic. During this phase, the team monitors checkout request error rates, pricing calculation latency, unusual order rejections, and logs related to code validation.

If results are stable, the team gradually expands usage scope. If error rates climb or totals are miscalculated, the team halts the rollout and disables the feature flag or shifts traffic back to the stable version. Rolling back application code is only safe if the old version remains compatible with the current schema and data. Thus, if the feature requires adding data fields, the team should deploy compatible schema changes before turning on the feature and clean up old structures only after the transition is complete.

This example demonstrates that deployment encompasses artifacts, configuration, data, traffic orchestration, and business verification. The goal is to bring changes to users at a controllable level of risk and have a way to respond when real outcomes differ from expectations.

## 7. Evaluating whether a deployment succeeded

A deployment should not be evaluated solely by a green pipeline status. Results must be examined at the service and user levels.

- **Correctness:** critical business flows work as expected; data is written and read accurately.
- **Availability:** the application starts, health checks pass, and users can access the service.
- **Performance:** latency, throughput, and resource consumption do not degrade beyond acceptable thresholds.
- **Security:** configuration, access permissions, and secrets are handled properly; the change does not introduce new security risks.
- **Traceability:** the artifact, configuration, timestamp, environment, and person or process executing the change can be identified.
- **Recoverability:** the team can halt the rollout, restore service, or roll forward within an acceptable timeframe.

At the process level, metrics commonly used to assess software delivery capability include deployment frequency, lead time from change acceptance to production, change failure rate, and time to restore service. These metrics must be read together: increasing deployment speed while driving up the failure rate is not a sustainable improvement.

## 8. Common mistakes

- **Treating deployment as copying files.** This view overlooks configuration, dependencies, data, traffic, and post-deployment verification.
- **Rebuilding artifacts for each environment.** Different packages can introduce hard-to-explain differences between staging and production.
- **Embedding secrets in release packages.** Hardcoded passwords or access keys inside artifacts are hard to rotate and can leak when packages are shared.
- **Shifting all traffic immediately without check criteria.** Incidents can cause widespread impact before the team detects them.
- **Assuming rollback is always simple.** Source code may revert to an older version while schemas or data have changed incompatibly.
- **Stopping work as soon as the pipeline reports success.** Configuration, dependency, or business bugs may surface only when the service handles live traffic.
- **Failing to assign someone to monitor after release.** Alerts may fire without timely intervention.

## 9. Principles to uphold

A reliable deployment process should uphold the following principles:

1. Version artifacts and maintain traceability back to source changes.
2. Promote the exact same tested artifact across environments; manage configuration separately per environment.
3. Automate repeatable steps and record execution outcomes for auditability.
4. Keep changes small and select a rollout strategy suited to the impact level.
5. Define health checks, monitoring metrics, and rollout halt criteria upfront.
6. Design data changes to remain compatible during transition periods.
7. Prepare and test rollback or roll-forward plans; do not assume reverting application code restores data.
8. Monitor the service after deployment and feed real-world feedback back to the development team.

Deployment is the link that turns a built software change into an operable, usable service. When artifacts, configuration, environments, data, rollout, and verification are managed as one unified process, an organization can release changes more frequently while keeping system reliability under control.
