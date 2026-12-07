# Linking Commits, Deployments, and Regressions in Production

When errors or latency rise after a release, teams often ask "which commit caused the problem?". To answer with evidence, you first need to know which artifact was actually pushed to production, which version is receiving traffic, and which request set exhibits the degradation signal. A vertical deployment marker line on a chart is only the starting point of an investigation.

This lesson belongs to the **CI/CD and Code Quality** chapter, guiding how to connect software delivery data with metrics, logs, APM traces, and change information in Datadog. The focus is tracing from commit to production behavior and evaluating a regression with clear evidence boundaries. All illustrative repositories, commits, versions, deployments, and metrics are fabricated for the lab; this lesson does not deploy, rollback, upload metadata, or modify real systems.

## 1. The Linking Chain Must Be Verified Step by Step

```mermaid
flowchart LR
    C["Repository + commit"] --> B["Build / test execution"]
    B --> A["Identified artifact"]
    A --> D["Deployment to environment"]
    D --> V["Actually serving version"]
    V --> T["Metrics / logs / traces"]
    T --> I["Detect and investigate regression"]
```

The diagram describes the evidence record required, not a claim that every arrow is automatically created by a single integration.

| Link | Question That Must Be Answered |
|---|---|
| Commit → build | Which revision did the build check out, and under what trigger? |
| Build → artifact | Which artifact was created, and can it be re-identified? |
| Artifact → deployment | Did the deployment use that artifact or rebuild a different one? |
| Deployment → running version | Which instances changed, when, and are old versions still present? |
| Version → telemetry | Does actual data carry the right tags and scope? |
| Telemetry → cause | Is there a supporting mechanism and comparison, or only time correlation? |

A pipeline success only proves CI conditions ran according to configuration and recorded outcomes. It does not prove that artifact is serving production or has no regressions.

Conversely, an error appearing in production does not automatically mean the latest commit is the cause. Configurations, data, feature flags, traffic, and dependencies can change independently of code.

## 2. Distinguish Commit, Version, Artifact, and Deployment

| Concept | Illustrative Identifier | Meaning |
|---|---|---|
| Commit | `COMMIT-LAB-B` | Code revision in a specific repository |
| Artifact | `ARTIFACT-LAB-202` | Specific build output, such as an image or package |
| Version | `release-lab-b` | Label used to distinguish the running application build |
| Deployment | `DEPLOY-LAB-08` | One application of an artifact/config to a specific scope |
| Environment | `prod` | Environment where behavior is being observed |
| Rollout scope | `region:lab-a`, canary group | Set of instances or traffic receiving the change |

Values containing LAB are instructional symbols, not real SHAs, digests, or resources.

One commit can be built multiple times with different dependencies or build configurations, producing different artifacts. One artifact can be deployed to staging and then production. One version can be redeployed or rolled back to at multiple times.

Therefore, do not use a single field in place of the whole chain. Even if choosing commit SHA as version, you still need deployment ID, environment, and timestamps to distinguish individual applications.

For image artifacts, records can preserve an immutable digest per your organization's registry mechanism. A mutable tag like `latest` is insufficient to distinguish multiple builds if reused. This is a traceability principle of the lesson, not a requirement that every Datadog deployment has a native digest field.

## 3. Build a Small Release Ledger

A fabricated record:

```text
Repository: checkout-lab
Revision used to build: COMMIT-LAB-B
CI execution: RUN-LAB-302
Artifact: ARTIFACT-LAB-202
Application version: release-lab-b

Deployment: DEPLOY-LAB-08
Service: checkout-lab
Environment: prod
Region / rollout group: lab-a / canary
Deploy tool start and end timestamps:
Traffic starts reaching version:
Relevant configuration / feature flags:
Runtime and telemetry verification outcome:
```

This is a descriptive record, not an API payload or generated config file.

Values must come from responsible sources:

- Build confirms the revision and output artifact.
- Deployment confirms the input artifact/configuration and rollout scope.
- Runtime confirms which version is actually present.
- Telemetry confirms service/environment/version are reported accurately.
- Investigators connect signals to impact.

Do not take `HEAD` on the investigator's machine during an incident to infer which revision was built yesterday. Nor should you use the commit of a repository holding deployment scripts as the application commit if they differ.

With PRs, merges, squashes, or cherry-picks, the actual built revision identifier may differ from the revision a reader remembers. Record the artifact's revision and map back to the PR/branch with evidence instead of guessing.

## 4. Unified Service Tagging Connects Runtime Context

Datadog Unified Service Tagging uses three reserved tags—`env`, `service`, and `version`—to connect context across signals. Version should distinguish different application code builds. [Unified Service Tagging Documentation](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/)

Example environment variables in an application using the Datadog tracer, assuming compatibility has been checked:

```text
DD_ENV=prod
DD_SERVICE=checkout-lab
DD_VERSION=release-lab-b
```

These lines illustrate values, not deploy commands. Complete setup depends on host, container, Kubernetes, or serverless; do not assume setting three variables in one place automatically tags every log and metric correctly.

If using Kubernetes, cross-check workload/pod labels with application config. If logs report one service while traces report another, searching by name can split the investigation.

Do not change service name per release to express version; keep service meaning stable and use version for releases. Also avoid giving different code builds the same version, as that mixes comparison cohorts.

Version is the context of the signal-emitting component. In a distributed trace, multiple services can run different versions; a version on checkout does not mean every dependency in the request shares the same release.

## 5. Attach Artifact Git Metadata to APM

Source Code Integration can link a running APM service to a repository and commit. Datadog guides embedding Git metadata into the artifact/runtime so the SDK attaches `git.commit.sha` and `git.repository_url` to telemetry. [Service Mapping Documentation](https://docs.datadoghq.com/source_code/service-mapping/)

Example reference values for supported `DD_GIT_*` usage:

```text
DD_GIT_COMMIT_SHA=<FULL_SHA_OF_ARTIFACT>
DD_GIT_REPOSITORY_URL=<APPLICATION_REPOSITORY_URL>
```

Capture the SHA at build time and pass the value matching the artifact into runtime. Do not take the checkout revision inside a deploy job if that job only downloads an artifact from another build. [Git Metadata via Environment Variables Documentation](https://docs.datadoghq.com/source_code/service-mapping/other/)

Languages have their own embedding mechanisms. For example, Java/Spring Boot has guides for embedding Git information into JARs; library and build environment requirements must be checked against current documentation. [Java Build Artifacts Documentation](https://docs.datadoghq.com/source_code/service-mapping/java/)

If the application uses an OpenTelemetry SDK, Datadog guides setting resource attributes `vcs.repository.url.full` and `vcs.ref.head.revision`. Do not assume Datadog SDK variables are read automatically by every OpenTelemetry SDK. [Git Information with OpenTelemetry SDKs Documentation](https://docs.datadoghq.com/source_code/service-mapping/opentelemetry/)

Accurate metadata setup helps find code, yet the metadata value remains an assertion to verify. If a pipeline injects the wrong SHA, a working code link can still open a revision that is not the running artifact.

## 6. Sync Repositories and Verify Code Links

Many source-code capabilities require an SCM provider integration along with appropriate Git information. Datadog provides guides for providers and metadata upload paths for corresponding scenarios. [Source Code Management Providers Documentation](https://docs.datadoghq.com/source_code/source-code-management/)

A lab setup checklist should verify:

1. The application repository is right and the integration has required scope/permissions.
2. The artifact carries Git metadata for the built revision.
3. Runtime telemetry displays accurate repository, commit, and version.
4. Code links open the right file/revision for a known event.
5. Paths and symbols/source maps are prepared if required by the product/language.

Code snippets/context links let you navigate from a stack frame or Datadog data to corresponding code; usage prerequisites vary by product. [Code Snippets and Context Links Documentation](https://docs.datadoghq.com/source_code/snippets-and-links/)

Do not infer that simply adding a repository URL to the Catalog makes every stack trace resolve source. Repository metadata, artifact tagging, and source context are related parts that must be verified separately.

Repository URLs should not contain credentials. When syncing or sharing data, keep permissions for viewing code, telemetry, and docs aligned with organizational policy; someone viewing a dashboard does not necessarily have permission to read the repository.

## 7. Keep Deployment and Observation Milestones Separate

In a rollout, there are multiple milestones:

| Milestone | Meaning |
|---|---|
| Build completes | Artifact is ready per CI outcome |
| Deploy starts | Tool begins applying the change |
| Instance ready | Part of runtime passes readiness conditions |
| Traffic starts | New version actually receives requests |
| First telemetry seen | Observability source receives first data for the version |
| Rollout finishes | Tool completes defined scope |
| Impact starts/ends | Business impact verified |

A new build may be deployed earlier without receiving traffic yet; first trace may arrive late due to low request volume or collection pipelines. Do not use first trace as deploy start unless a definition permits it.

Datadog Deployment Tracking displays when traces for a version were first/last seen. That is an observation milestone and should be cross-checked against the deploy source when building timelines. [Versions Deployed Documentation](https://docs.datadoghq.com/tracing/services/deployment_tracking/#versions-deployed)

Fabricated example:

```text
09:00 +07:00 — Deploy starts.
09:02 — New instances ready.
09:05 — Canary traffic begins.
09:06 — First trace seen for release-lab-b.
09:12 — Tool completes selected rollout step.
```

Do not write "errors started at 09:06 because deployment happened at 09:06" solely because the chart first showed data there. Record date, timezone, source precision, and observation window clearly enough for readers to understand sequence.

## 8. Compare Versions on APM Service

With `version` reported accurately, APM Service can inspect requests/errors by version and open the two-version comparison page. That page helps compare error types and endpoints on requests, latency, and errors. [Deployment Comparison Documentation](https://docs.datadoghq.com/tracing/services/deployment_tracking/#deployment-comparison)

Reading sequence in an environment with data:

1. Select the right service and environment.
2. Select a time range covering the version to inspect.
3. Confirm which version is receiving traffic, and in what scope.
4. Open version comparison and check the selected baseline.
5. Drill into key endpoints, request counts, error rate, and latency.
6. Open related traces/logs to examine the mechanism.
7. Cross-check the release ledger to trace back to artifact and commit.

Names, UI layout, and available data may differ by configuration. You do not need to create monitors or run deployments to perform this reading exercise.

Illustrative APM query, when tags exist:

```text
service:checkout-lab env:prod version:release-lab-b
```

If adding region or resource, use actual fields/tags from a known event rather than guessing. Logs Explorer and APM do not necessarily share identical paths for every attribute.

A distributed trace involving multiple services must be read per relevant span. When inspecting checkout version B, do not filter so every dependency must also have version B; each service has its own releases.

## 9. Do Not Let a Canary Be Hidden in Aggregate Numbers

Lab data in the same window, endpoint, and selected scope:

| Version | Recorded Requests | Errors | Error Rate |
|---|---:|---:|---:|
| `release-lab-a` | 4,500 | 45 | 1% |
| `release-lab-b` | 200 | 20 | 10% |
| Total | 4,700 | 65 | about 1.38% |

The overall error rate of about 1.38% can look small while the canary version has 10% errors in the observed sample. Conversely, the absolute error count of 45 in A being larger than 20 in B does not mean A is worse.

Every rate requires numerator and denominator from the same set:

```text
Error rate B = errors of B / requests of B
             = 20 / 200 = 10%
```

Do not divide B's errors by the total requests of A and B combined and call that B's error rate.

Check comparability:

- Does the canary receive the same endpoints, tenants, and traffic mix?
- Are regions, infrastructure, feature flags, or configurations different?
- Is there warm-up or cold cache in the new cohort?
- Is error measurement consistent, and are any request types omitted?
- Are sample count and window sufficient to answer the question?

A canary receiving mostly heavy requests can have a higher overall rate even with identical code. A low-traffic canary may not have encountered rare bugs yet. Version comparison is observational evidence, not automatically a randomized experiment.

If observing 0 errors across 3 requests, report only that observed result. Do not turn it into "zero risk" or confirmation that all business flows are healthy.

## 10. Define Regression by Function and Signal

In this lesson, a production regression is degradation relative to expected behavior or a suitable baseline after a change requiring investigation. It can manifest as new errors, higher error rates, higher latency, higher resource usage, or wrong business outcomes.

A fabricated contract:

```text
Function: create and confirm orders.
Scope: checkout-lab, prod, region lab-a, specified endpoint.
Baseline: version A cohort under recorded comparison conditions.
Signals: requests, error rate, latency, and business outcomes.
Window: long enough to observe both rollout and post-change response.
Limitations: sampling/coverage, untested user cohorts.
```

The contract does not impose a universal threshold for all systems. What constitutes a notable shift depends on impact and team policy.

When reading latency:

- Compare the same endpoint and request type before looking service-wide.
- Check distributions/percentiles with sample sizes and time windows.
- Do not add dependency p95s to construct end-to-end request p95.
- Do not assume a lower mean means every user got faster.
- Check whether fast-failing requests make total latency look better.

If the backend returns an error early instead of waiting long, latency can drop while user experience worsens. If filtering only to successful requests, record that filter to avoid omitting part of the impact.

Do not sum request counts across services in a distributed trace into user action counts. To evaluate orders or transactions, use appropriate business sources and agreed counting rules.

## 11. Move from Regression Signal to Code with Evidence

An investigation path can start from a version's error rate, then move to traces, logs, source context, and the change list.

Fabricated example:

```text
Observation:
Version B has elevated timeouts on the order-creation endpoint in lab scope.

Trace:
A group of requests spends significant time waiting on connections.

Log:
Contains effective configuration values and matching wait messages.

Source / changes:
Artifact B carries COMMIT-LAB-B; the diff to review modifies related configuration paths.

Hypothesis:
Configuration/logic changes may increase waiting under observed load conditions.
```

Each line needs a source and boundaries. A diff containing a seemingly related line does not prove that line caused every timeout. A long dependency span also does not prove execution inside the dependency is the slow part.

Verification questions:

1. Does commit metadata match the artifact actually receiving requests?
2. Is the suspected change actually active in the failing cohort?
3. Does the predicted mechanism appear in traces/logs/metrics?
4. How does the unaffected cohort behave?
5. Is there a common cause such as load or another dependency?
6. What additional source is needed to refute or strengthen the hypothesis?

Explicitly separate observations, inferences, and unknowns. Do not let a code link automatically turn correlation into causation.

When a release spans multiple commits, do not inspect only the head commit. Understand the full set of changes from the prior version to the running version, including dependencies, build config, and related code.

## 12. Config, Feature Flags, and Data Can Change While Version Stays Constant

Version usually identifies application code, yet behavior depends on many other conditions.

Lab examples:

| Running Code | Other Change | What to Record |
|---|---|---|
| A unchanged | Feature flag enables a code path | Target recipients of flag and effective time |
| B new | Pool config differs between two regions | Runtime values and configuration source |
| C unchanged | External dependency degrades | Timestamps, scope, and affected requests |
| D unchanged | Input data has a new distribution | Workload type and permitted evidence |
| Same commit | Different dependency/build image | Specific artifact and build environment |

Do not invent a new version for every config change if the organization follows another convention. Have an appropriate way to record changes and correlate with runtime for investigation; do not stuff all context into an unmanageable version string.

For feature flags, "code deployed" and "users start hitting the new path" are two separate milestones. Preserve flag rollout percentage to avoid misattributing when impact began.

For migrations, data, or schema changes, rolling back code may not reverse all state. Records should capture side effects and compatibility before deciding mitigation.

If errors rise while version is unchanged, still investigate. Seeing no new deployment does not prove nothing changed in the system.

## 13. Interpret New Error Signals and Regressions in Error Tracking Correctly

Deployment Tracking compares observed error types; a type unseen in the prior version does not prove the newer version introduced it. Rare errors may simply not have appeared in the earlier sample. [Error Comparison Documentation](https://docs.datadoghq.com/tracing/services/deployment_tracking/#error-comparison)

In Error Tracking, Regression Detection has a specific meaning: a Resolved issue reappears in a new version under documented conditions; if versions are absent, an error reappearing after resolution can also be flagged as Regression. The issue transitions to For Review. [Regression Detection Documentation](https://docs.datadoghq.com/error_tracking/regression_detection/)

Therefore distinguish:

| Phrase | Meaning in Investigation |
|---|---|
| Newly observed error type | Not seen in the selected baseline |
| Error Tracking Regression | Issue meeting the product's status/version mechanism |
| Performance regression | Latency or resource degradation per analytical definition |
| Business regression | Functional outcomes degraded per business evidence |
| Root-cause commit | Conclusion requiring supporting mechanism and data |

A Regression label does not pinpoint which specific commit inside a release caused the bug. A latency increase also does not need an exception grouped by Error Tracking to merit investigation.

When confirming a fix, check version, traffic, and post-fix window. "Error no longer seen" can mean that flow was not called or data has not arrived, not necessarily that the bug is gone.

Keep issue identity, status, and related versions in records so teams do not open duplicate tickets for the same history and lose context.

## 14. Watchdog Helps Surface Deployments Needing Attention

Watchdog's Automatic Faulty Deployment Detection compares a new version against prior versions to find new error types or elevated error rates. Results can appear on APM Service/resource pages and as events. [Automatic Faulty Deployment Detection Documentation](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/)

This is a signal aiding triage priority, to be read alongside impact, scope, and runtime evidence. Do not treat a banner as an automatic rollback command without matching policy and authority.

Documentation lists several reasons a deployment with errors might not get flagged: insufficient recent baseline, non-new errors, rare/transient errors, or error rate not rising significantly over prior baseline. Not being flagged does not prove a release is safe. [Why a New Deployment Was Not Flagged Documentation](https://docs.datadoghq.com/watchdog/faulty_deployment_detection/#why-did-a-new-deployment-not-get-flagged-as-faulty-despite-having-errors)

Events can be tracked with monitors under configured conditions, such as searching `tags:deployment_analysis`. This lesson only notes the usage path; do not create monitors or send notifications.

A functional bug emitting no error telemetry, a latency regression, or a silent data corruption may require other signals. Choose checks based on critical functionality, not solely automated exception detection.

Automated detection reduces time to find clues; verifying the commit–artifact–runtime chain and root cause still requires accurate data.

## 15. Distinguish APM Deployment Tracking, CD Visibility, and DORA

Deployment-related capabilities answer different questions:

| Capability | Primary Question |
|---|---|
| APM Deployment Tracking | Which versions are active and how do they behave in service telemetry? |
| CD Visibility | How was a deployment executed, and what changes did it bring to an environment? |
| DORA Metrics | What is software delivery performance per configured events and measurement rules? |
| CI Visibility | Which pipeline/job built, tested, or ran related work? |
| Source Code Integration | Which repository/commit/file can the data link to? |

Do not send the same JSON snippet to every product expecting all five links to materialize. Each source has its own schema, setup, and scope.

Current docs list CD Visibility in Preview, limited to participating organizations. CD Code Changes Detection requires service/environment, repository, and commit; with multiple services in a repository, define appropriate source paths to identify relevant changes. [Code Changes Detection Documentation](https://docs.datadoghq.com/continuous_delivery/features/code_changes_detection/)

Detected code changes help narrow scope, not conclude every listed commit caused the impact. Check which prior deployment serves as the reference milestone, service scope, and related Git history.

DORA can source deployments from APM Deployment Tracking or API/CLI when selected and configured. Git metadata and repository syncing are needed for corresponding links and change lead time. [DORA Deployment Data Sources Documentation](https://docs.datadoghq.com/delivery_performance/dora_metrics/setup/)

An event saying deploy succeeded is not proof the application has no bugs. A new version appearing in APM also does not automatically provide exact deploy tool timestamps.

In the lab model, pick a primary source per question and store connections among them. If the organization already manages deployment events, avoid adding a duplicate source without aligning definitions and counting units.

## 16. Mitigate by Impact and Verify Separately from Root-Cause Conclusions

When a regression is causing impact, teams may need to shrink rollout scope, halt expansion, adjust config, toggle off flags, or rollback per runbook. Decisions rely on risk and current permissions; this lesson does not execute those operations.

A fabricated decision record:

```text
Confirmed impact:
Version B has elevated error rate on the order-creation endpoint in lab scope.

Unknowns:
Exact mechanism; potential impact beyond inspected cohort.

Mitigation options:
Options evaluated by owners per runbook.

Checks before acting:
Ability to revert to old artifact/config, data compatibility,
side effects already occurred, dependencies, and items needing reconciliation.

Post-action evidence:
Actual version/traffic, errors/latency, functional checks, and business state.
```

Do not treat rolling back code as reversing migrations, data, or external side effects. If the old artifact is incompatible with the new state, evaluate options before acting.

After mitigation, verify piece by piece:

1. What outcome did the command or tool report?
2. Which version is runtime actually executing in which scope?
3. Is traffic still reaching the failing cohort?
4. Have technical signals improved within an appropriate window?
5. Have business impact and reconciliation tasks ended?

Rolling back while throttling traffic and adding resources may restore service yet make it hard to isolate each action's effect. Record "improved after combined measures" when evidence supports only that level.

Root cause must still be analyzed after stabilization. Do not reproduce failures in production merely to collect stronger evidence for a postmortem.

A suspected release may be just one factor in a chain: new config, high load, and retries interacting. Improvement actions should tie to verified factors rather than merely changing commit approval workflows.

## 17. Exercise: Trace a Failing Canary

This exercise can be completed entirely with tables and drafts. Timestamps use date 2026-11-29, timezone +07:00.

### 17.1. Build and Rollout Record

```text
Repository: checkout-lab
Version A: release-lab-a, artifact ARTIFACT-LAB-201, commit COMMIT-LAB-A
Version B: release-lab-b, artifact ARTIFACT-LAB-202, commit COMMIT-LAB-B

08:40 — CI build/test ARTIFACT-LAB-202 completes per lab configuration.
09:00 — DEPLOY-LAB-08 starts in prod, region lab-a.
09:02 — New instance set reaches readiness.
09:05 — Canary starts receiving traffic.
09:06 — First trace observed for version B.
```

First task: explain what each source proves. Specifically, CI success at 08:40 does not prove B served before 09:05; first trace at 09:06 also does not prove deploy started then.

Verify three critical links: artifact's commit, deployment's artifact, and telemetry's version. If a link lacks evidence, mark missing rather than inferring from names.

### 17.2. Read Production Numbers by Cohort

Window 09:05–09:10, same endpoint and defined filters:

```text
A: 4,500 requests, 45 errors.
B: 200 requests, 20 errors.
Both: 4,700 requests, 65 errors.
```

Compute 1%, 10%, and about 1.38% as shown earlier. Explain why service-wide totals can mask canary issues.

Additional facts:

```text
B primarily receives a selected group of users.
That group has a higher share of payment paths than A.
Unique user counts or full transaction statuses are not yet available.
```

Do not conclude version B fails 10% for all users. Propose comparing identical paths and matching cohorts; keep requests distinct from users/transactions.

### 17.3. Inspect Source Context

A trace from B shows:

```text
service: checkout-lab
env: prod
version: release-lab-b
Git metadata: COMMIT-LAB-B in repository checkout-lab
Symptom: high connection wait time on the path under investigation
```

Suppose the code link opens the exact revision per the build record. Learners should explain that this narrows down code but does not prove one specific line caused the error.

If Git metadata instead points to `COMMIT-LAB-A`, temporarily treat the identifier chain as inconsistent. Inspect metadata embedding/injection, artifact, and deploy job before using links for conclusions.

Do not overwrite tags solely to match the release ledger before knowing which source is wrong. The goal is identifying the real artifact and reporting mechanism.

### 17.4. Bring Config and Flags into Hypotheses

Additional info:

```text
Canary B has a different pool setting.
A feature flag is also enabled for part of the cohort.
Which factor determines wait time is not yet verified.
```

Write at least two hypotheses:

- Pool setting contributes to higher waiting under relevant load conditions.
- The path altered by the flag changes workload or calls a different dependency.

For each hypothesis, specify data that could strengthen it and data that could weaken it. Do not pick B's code as the cause solely because both changes occurred near deployment.

### 17.5. Verify After Simulated Mitigation

Suppose the team is authorized to cut canary traffic and apply the evaluated mitigation. Afterward, check:

```text
Version/traffic distribution:
Which instances still hold B, and do requests still reach them?

Signals:
Errors, latency, endpoints, and post-action window.

Business:
Do earlier timed-out transactions require reconciliation?

Evidence:
Milestones and outcomes per source; uncovered limitations.
```

If B no longer receives requests and shows no new errors, you cannot conclude B's code is fixed. You may only have routed traffic away from the failing path.

If errors drop after multiple interventions, note conclusion limits. Handover notes must distinguish recovery outcome, root-cause hypotheses, and follow-up fixes.

### 17.6. Exercise Deliverable

Draft a record containing the release ledger, timeline, cohort comparison table, one sample trace/source link, hypotheses, and recovery verification criteria. All identifiers remain lab data.

A new reader must know which revision goes with which artifact, which deployment pushed it to which scope, which evidence shows degradation, and which conclusions still lack data.

## 18. Investigate When the Linking Chain Breaks

| Symptom | Investigation Direction |
|---|---|
| New version not visible in APM | Any traffic and traces? Actual tags, service/env, time window, collection pipeline |
| Version present without Git context | Do artifact/runtime carry right metadata; do SDK and setup support it? |
| Code link opens wrong revision | Source SHA, application repository, build/deploy checkout, and injection method |
| Multiple artifacts share one version | Version convention and label reuse |
| Deployment reports done yet runtime runs old build | Rollout scope, unchanged instances, traffic, and source status |
| Errors do not drop after rollback | Actual runtime/traffic, config/flags, data, or dependencies still affecting |
| Old error type unseen in new build | Traffic, sampling, time window, and rare-error probability |
| Overall rate differs from cohort rate | Denominators, endpoints, workload, and traffic distribution |
| CD shows no code changes | Event source, service/env/Git info, sync, and source paths |
| Watchdog does not flag despite errors | Feature scope, baseline, and other signals to inspect |
| Failing request lacks sample trace | Coverage/retention/sampling; use suitable alternative sources |

This table guides investigation and does not guarantee every symptom has one cause or every source is available.

A pilot check should use a known release, a known artifact, and a concrete runtime event. From there verify forward to repository/commit and backward from the deployment ledger.

Keep permission boundaries clear: valid metadata does not mean everyone can read source or logs. If an investigator lacks permissions, record who provides evidence per policy rather than copying sensitive data into a broader location.

Versioned telemetry can increase cardinality; do not add request IDs, tenant IDs, or high-churn dimensions as metric tags solely to create links. Use logs/traces or storage suited to needs and cost limits.

A release lacking complete data should be reported as "insufficiently verified", not assumed healthy. Improving observability is part of software delivery work and needs owners and concrete acceptance criteria.

## 19. Common Mistakes

| Mistake | Appropriate Understanding |
|---|---|
| Latest commit in repository is production code | Trace artifact/runtime back to the actual built revision |
| CI pass means deploy succeeded and prod is healthy | Verify deployment and runtime signals separately |
| Version equals deployment ID in all systems | Keep code identity separate from rollout instance |
| `latest` tag suffices to compare builds | Use identifiers traceable to a specific artifact |
| First trace is when deploy started | Distinguish observation milestone from deploy tool milestone |
| Larger total errors means worse version | Compare error rates over proper denominators and cohorts |
| Canary has few absolute errors so ignore it | Read rates, traffic share, and consequences |
| A newly observed error type proves caused by new version | Check baseline, rare bugs, scope, and mechanism |
| Every regression is an Error Tracking Regression label | Distinguish product semantics from perf/business regressions |
| Working code link proves metadata is right | Cross-check against artifact and build revision |
| No Watchdog alert means release has no issues | Check signals and scopes not covered by that detector |
| Rollback stopped errors so there was one single cause | Record concurrent changes and unisolated factors |
| Unchanged version means nothing changed | Check configs, flags, dependencies, data, and infra |
| One version tag applies to every service in the trace | Read context per service/span |
| No more traffic to B means B is fixed | Distinguish impact mitigation from code fix and fix verification |

When numbers or identities conflict, check sources before increasing certainty in conclusions. A chain of links that looks complete in the UI still needs accurate semantics.

## 20. Handover Template and Completion Criteria

Fabricated template to fill in:

```text
Service / environment / region / function:
Repository:
Actual artifact commit:
CI execution and outcome:
Artifact and traceable identifier:
Runtime version:
Deployment ID / source / scope:

Deploy start / finish:
Readiness / traffic start:
First/last telemetry seen:
Impact start / end:
Date, timezone, and precision:

Verified runtime tags:
Verified Git metadata and code context:
Config / flags / dependencies / data changed in same period:

Baseline and comparison cohort:
Requests / errors / unit / denominator:
Latency and scope:
Traces / logs / metrics / business evidence:
Observational assessment:
Hypotheses, supporting/refuting evidence:
Limitations and unknowns:

Mitigation decision per process:
Post-action runtime / traffic result:
Functional recovery evidence:
Remaining reconciliation work:
Follow-up improvement, owner, and verification criteria:
```

Learners complete the lesson when they can link commit, artifact, deployment, and production version with evidence, then compare behavior within the right scope. For the canary lab, they must explain denominators, cohort limits, differences between deploy and observation milestones, while avoiding treating a single error label or temporal proximity as causal proof.

A solid traceability chain helps teams find the right change to investigate and verify mitigation faster. Keep identifiers consistent, timestamps clear, and conclusions aligned with evidence so production data informs software delivery decisions.
