# Reviewing Pipelines Using Execution Results and Real Handoff Needs

A GitLab CI/CD pipeline can be syntactically valid yet fail to meet how development and operations teams actually deliver software. A pipeline can run green while skipping a critical check, spend too long waiting for runners, produce artifacts lacking information needed for release, or deploy cleanly in a test environment while lacking instructions for operations to take over. Therefore, pipeline design should be reviewed using data from real runs and cross-checked against recipient handoff requirements.

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deployment. Post-adoption reviews confirm these steps work together properly, manage artifacts, caches, and secrets appropriately, and support merge requests and release environments safely.

## Goals of a Pipeline Review

A pipeline review should answer four questions:

1. Does the pipeline execute the exact checks and actions the team committed to?
2. Are results stable, fast enough, and explainable when failures occur?
3. Are output deliverables traceable back to the commit, configuration, and run that produced them?
4. Does the receiving team have sufficient artifacts, evidence, documentation, and permissions to deploy, operate, or recover?

A `success` status only indicates GitLab evaluated the pipeline as completing successfully under its current configuration. It does not prove every mandatory check ran, artifacts are retained long enough, the target environment was updated correctly, or operations received complete handoff details. Reviewers must inspect overall pipeline status, individual job statuses, and the business outcome of the handoff.

## Define Criteria Before Inspecting Results

Before opening pipeline history, establish which workflow the pipeline serves and who receives the output. A merge request pipeline usually prioritizes fast feedback, quality checks, and keeping unsafe changes out of the main branch. A release pipeline additionally requires version identification, traceable artifacts, deployment controls, and handoff evidence. Scheduled pipelines may serve periodic checks, synchronization, or maintenance.

| Dimension | Questions to Align On | Evidence to Look For |
| --- | --- | --- |
| Functional correctness | Which required jobs must run per change type? | Job list, `rules`, `workflow:rules`, pipeline outcomes |
| Quality | Which tests and quality checks are release gates? | JUnit, coverage, analysis reports, security scan results |
| Speed | Do wait times and runtimes meet feedback needs? | Job creation times, job duration, pipeline duration, runner queue |
| Stability | Are failures recurring, environment-dependent, or sporadic? | Job history, logs, retries, runners, and failure categories |
| Artifacts | Can the exact package be traced back to its commit? | Name, version, checksum, pipeline ID, artifact retention |
| Deployment | Are environments, permissions, and approvals properly controlled? | Deployment jobs, environment history, approvals, and smoke tests |
| Handoff | Can recipients proceed with deployment or handle incidents? | Handoff package, docs, owners, rollback procedure |

Criteria should be verifiable. For example, "the pipeline must be fast" is too vague; teams should specify target feedback times for merge requests and track duration percentiles across runs. "Has tests" is also insufficient; specify which test suites are mandatory, which reports must be stored, and who handles failures.

## Collect Evidence from Real Runs

Do not draw conclusions from a single recent pipeline. Select representative runs reflecting how the system is used: merge requests, pushes to the main branch, release tags, scheduled pipelines, and downstream pipelines if any. When a pipeline type spans multiple branches or environments, inspect differing conditions such as protected branches vs. regular branches.

For each run, record at least:

- Pipeline ID, URL, commit SHA, ref or tag, and `CI_PIPELINE_SOURCE`.
- Run timestamp, final status, and total duration.
- Failed, skipped, canceled, retried, or manual-waiting jobs.
- Jobs with unusual execution duration or runner wait time.
- Test, analysis, and security reports, plus deployment outcomes.
- Created artifacts, retention periods, and links to commits or versions.
- Modified environments and post-deployment verification results.

In GitLab, you can start from the project's Pipelines page, open individual pipelines to inspect the graph and job statuses, and open logs for jobs under investigation. Use merge requests, test reports, artifacts, environments, and deployment history for added context. If aggregating data via API or internal reporting, save filters, date ranges, and calculation methods so others can reproduce your conclusions.

### Interpret Pipeline Statuses Accurately

Different statuses carry different meanings. Do not lump all non-running jobs together as failures, and do not treat a green pipeline as proof every step executed.

| Status or Signal | How to Interpret During Review |
| --- | --- |
| `success` | Pipeline finished under current configuration; still check allowed-to-fail jobs and whether mandatory steps were skipped |
| `failed` | A job failed the pipeline; determine whether the cause was source code, config, dependencies, runners, or external services |
| `canceled` | Pipeline or job was canceled; determine if triggered by user, a newer pipeline, timeout, or auto-cancel |
| `skipped` | Job did not run due to conditions or dependencies; confirm skipping was intentional |
| `manual` / waiting | Requires an authorized user to trigger or confirm; verify whether this is an intended release gate or an unresolved bottleneck |
| `allowed to fail` | Job configured not to block pipeline on failure; assess whether that result is genuinely optional |
| `retry` | Job reran; record the initial failure and root cause rather than looking only at the final passing attempt |

In particular, inspect `allow_failure`, `rules`, `when`, `needs`, and `workflow:rules`. A security check job with `allow_failure: true` will not block the pipeline even when findings exist. A job excluded by `rules` cannot count as checked. A deployment job sitting in `manual` state is not a completed deployment.

## Analyze Jobs, Duration, and Stability

The overall pipeline shows the final outcome; the job detail view reveals bottlenecks. For slow jobs, separate runner wait time from script execution time. If many jobs queue for runners simultaneously, the cause may lie in runner capacity, tags, executors, or concurrency limits. If jobs start quickly yet scripts run long, review build commands, test suites, dependency downloads, caching, and external service calls.

Track trends across multiple runs rather than relying on an average of just a few runs. Useful metrics include:

| Metric | How to Read | Meaning |
| --- | --- | --- |
| Pipeline success rate | Successful pipelines divided by total completed pipelines in the same scope; state clearly how canceled runs are handled | Reflects overall reliability, but must be segmented by source and pipeline type |
| Pipeline duration | Track median and p95 by pipeline type | Median describes typical runs; p95 reveals the slow tail |
| Runner wait time | Compare job creation time vs. when the runner starts executing | Surfaces missing runners, tag mismatches, or concurrency limits |
| Job retry rate | Number of retried jobs relative to total jobs executed | Indicates flaky tests, unstable services, or infrastructure errors |
| Failure rate by cause | Categorize failures by source code, config, runner, dependencies, and external services | Helps target fixes to the right layer |
| Flaky test rate | Track tests changing outcomes across identical run conditions | Identifies unreliable tests and eroded confidence in test signals |
| Cache hit usefulness | Compare duration and dependency download logs between cached and cold-cache runs | Evaluates whether caching speeds runs while staying accurate |

Do not optimize duration by dropping mandatory checks or raising retry counts unconditionally. Retries can mask transient errors, yet they can also hide flaky tests or degrading services. When using `retry`, restrict failure types and retry counts purposefully, then track retry frequency as a quality metric.

Caching is an acceleration mechanism, not storage for handoff deliverables. Caches can expire, be evicted, or be absent on another runner. Use artifacts or registries for outputs passed between jobs or released; verify the pipeline still produces valid deliverables on a cold cache.

## Verify Quality and Test Evidence

Test jobs are valuable only when results are readable, traceable, and tied to the exact commit. Verify:

- Which test suites ran, which were skipped, and why.
- Pass, fail, and skip counts and durations; determine if failing tests recur.
- Whether reports are exported in the right format and rendered in GitLab.
- Whether coverage or quality thresholds are enforced against agreed criteria.
- Whether security, dependency, and code quality checks actually act as blocking gates where required.
- Whether logs give enough diagnostic detail without exposing tokens, passwords, or sensitive data.

For instance, a test job can save a JUnit report so reviewers can inspect individual test results:

```yaml
unit_test:
  stage: test
  script:
    - mkdir -p reports
    - ./scripts/test.sh --junit reports/junit.xml
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    paths:
      - reports/
    expire_in: 14 days
```

The test command in the example is a project script that must produce `reports/junit.xml`. During review, open the Test report to confirm GitLab parsed the report; if the job failed before creating the file, record that no report exists rather than assuming the suite ran completely. Never write secret contents into reports or logs for troubleshooting convenience.

## Verify Artifacts and Traceability

Artifacts form part of the handoff contract between jobs and between producers and recipients. A package is safe to use only when you know where it came from, what it contains, and that it remains available as long as needed.

Check these properties:

1. **Identity:** package name, version, commit SHA, tag, and pipeline ID.
2. **Integrity:** checksum or signature if required by release policy.
3. **Contents:** executables, sample configs, migrations, manifests, reports, and required docs.
4. **Consistency:** deployment jobs consume the exact artifact built by the tested pipeline; do not rebuild a separate package at deploy time without justification and verification.
5. **Retention:** `expire_in` covers review, approval, release, and post-release investigation windows.
6. **Access control:** only authorized users and jobs can download or use the artifact.

For example, a packaging job creating a single traceable archive:

```yaml
package_app:
  stage: package
  script:
    - mkdir -p dist
    - ./scripts/build-release.sh
    - sha256sum dist/app.tar.gz > dist/app.tar.gz.sha256
  artifacts:
    name: "app-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/app.tar.gz
      - dist/app.tar.gz.sha256
    expire_in: 30 days
```

During review, download the artifact from a sample pipeline and verify the file, checksum, name, and matching commit. If the release process must retain packages longer than artifact expiration, promote verified packages to a package registry or an appropriate release storage system. Do not rely on caches to hold release packages.

## Evaluate Deployment and Operational Handoff

A pipeline can build and test cleanly yet remain unready for handoff. Recipients need to know which package is deployed, where it deploys, what configuration it requires, who approves it, and how to handle failed deployments.

Audit deployment jobs and environments using these questions:

- Does the deploy job run only on the right branch, tag, or pipeline source?
- Does the environment declared in `environment:name` match the real target?
- Are secrets stored in CI/CD variables or a secret manager and restricted by permissions, protected refs, and environment scope?
- Are approval controls enforced before changing production?
- Are concurrent deployments to the same environment serialized when necessary, e.g., with `resource_group`?
- Do smoke tests or health checks run after deployment?
- Are rollback instructions, rollback triggers, and accountable owners documented?
- Can deployment history be traced back to the corresponding commit, pipeline, and artifact?

Example staging deployment job consuming the exact artifact from packaging:

```yaml
deploy_staging:
  stage: deploy
  needs:
    - job: package_app
      artifacts: true
  environment:
    name: staging
  resource_group: staging
  rules:
    - if: '$CI_PIPELINE_SOURCE == "push" && $CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
      when: manual
    - when: never
  script:
    - ./scripts/deploy.sh dist/app.tar.gz
    - ./scripts/smoke-test.sh staging
```

In this example, the job appears only for pushes to the default branch and requires manual execution. `resource_group` serializes jobs targeting the same deployment resource. Environment protection settings and approval permissions must be verified in project Settings; YAML alone cannot prove recipients hold the right permissions. Deployment scripts should read secrets from the runtime environment and avoid printing their values to logs.

For production, verify approval workflows and environment protections against organizational policy. Pipeline reviews should inspect approved, rejected, canceled, and failed deployment paths so recipients understand real behavior.

## Cross-Check Handoff Needs Against Pipeline Outputs

Before marking handoff complete, create a traceability matrix between the receiving team's requirements and actual evidence. A requirement counts as met only when there is concrete output or a clearly assigned owner for steps outside the pipeline.

| Recipient Need | Deliverable or Evidence to Hand Off | Verification Method |
| --- | --- | --- |
| Know which version is released | Tag, commit SHA, pipeline ID, and package version | Cross-check metadata between pipeline and artifact |
| Install or deploy successfully | Artifacts, sample configs, deploy order, and variable names needed | Test following the guide in an appropriate environment |
| Know release quality | Test reports, coverage, and required scan reports | Inspect reports tied to the exact pipeline and commit |
| Know system-impacting changes | Release notes, migrations, or configuration changes | Review contents and verify compatibility |
| Troubleshoot incidents | Required logs, smoke tests, dashboards, or diagnostic guides | Check access permissions and walk through procedures |
| Recover / roll back | Prior version artifacts, backups or migration rollbacks, and guides | Rehearse or verify a tested recovery procedure |
| Know who owns handoff | Owning team, on-call contact, and internal escalation channel | Confirm recipients and responsibilities are agreed |

Never record secret values in handoff docs. Record only variable names, purposes, where they are configured, and which user or group is authorized to provision values. If a step requires actions outside GitLab, state the owner and how completion is confirmed.

## Record Findings and Maintenance Decisions

Useful findings include evidence, impact, and proposed action. Avoid vague notes like "pipeline is unstable" or "job runs slow." Point to pipeline IDs, jobs, timestamps, relevant logs, recurrence counts, and user impact.

Prioritize findings by impact:

| Severity | Examples | Action |
| --- | --- | --- |
| Critical | Secrets printed in logs; pipeline allows release when mandatory checks are skipped; artifact origin cannot be traced | Block release or revoke access per procedure; resolve before continuing |
| High | Deployment to wrong environment; untraceable release package; mandatory tests fail without blocking pipeline | Fix configuration or control gates and re-verify on the affected flow |
| Medium | Frequent retries, flaky tests, long runner queues, artifacts expiring before review finishes | Create a maintenance task with owner and due date; monitor trend after fix |
| Low | Hard-to-read logs, inconsistent job or artifact naming, minor gaps in handoff docs | Improve incrementally to reduce operational and support cost |

Each finding should have an assignee, deadline, completion criteria, and a verification pipeline run. When editing `.gitlab-ci.yml`, explicitly note which pipeline types, jobs, and environments are affected. Do not widen rules just to turn a pipeline green if doing so runs checks or deployments in inappropriate contexts.

## Iterative Review and Improvement Process

A review cycle can follow this sequence:

1. **Lock scope:** specify project, time window, pipeline types, branches, tags, and environments under review.
2. **Lock criteria:** align on mandatory checks, duration targets, artifact requirements, and handoff contents.
3. **Sample runs:** pick representative pipelines, including both passing and failing runs where relevant.
4. **Review overall outcomes:** analyze statuses, durations, skipped jobs, retried jobs, and manual actions.
5. **Inspect evidence:** open logs, test reports, scan reports, artifacts, runners, and deployment history.
6. **Verify handoff:** check versions, checksums, docs, configs, permissions, approvals, smoke tests, and rollback.
7. **Log findings:** document evidence, impact, severity, owner, and completion criteria.
8. **Apply controlled fixes:** adjust rules, jobs, stages, runners, caches, artifacts, or guides per confirmed findings.
9. **Rerun and compare:** test with the same pipeline type and equivalent conditions; confirm no mandatory checks were dropped or altered unexpectedly.
10. **Update handoff:** refine instructions and details for the receiving team; link pipelines and artifacts as evidence.

After making changes, verify both happy paths and relevant edge cases. For example, when editing `rules`, test push, merge request, and tag pipelines within scope. When editing artifacts, confirm downstream jobs download the right files. When editing deployments, verify permissions, environments, and cancellation behavior.

## Pipeline Review Report Template

The following template helps teams record findings consistently so future maintenance cycles can pick up seamlessly:

```text
Project:
Review period:
Reviewer:
Pipeline type / ref / environment:

Representative pipeline ID and URL:
Commit SHA / tag:
Overall outcome:
Pipeline duration:
Failed / skipped / manual / retried jobs:
Test reports and scan results:
Artifacts, checksums, and retention:
Deployment and smoke tests:

Findings:
- Evidence (pipeline ID, job, log, or report):
- Impact:
- Severity:
- Action:
- Owner:
- Verification criteria for closure:

Missing handoff needs:
Receiving person/team:
Links to docs and artifacts:
Decision: Pass / Conditional Pass / Fail
Open conditions or action items:
```

## Practical Example: A Green Pipeline Not Yet Ready for Handoff

A team has a pipeline with lint, unit tests, build, and staging deploy. Recent history shows nearly every pipeline marked `success`. Upon closer review, the team discovers:

- The dependency check job has `allow_failure: true`, even though release policy requires resolving critical vulnerabilities before release.
- Unit tests use retry; one test frequently fails on the first attempt and passes on retry.
- Build artifacts expire sooner than the release team's approval window requires.
- Staging deployment has smoke tests, but handoff docs omit required environment variables and rollback steps.

The team refuses to sign off on the pipeline based on green status alone. They record four separate findings, assign severities, and assign owners. They then enforce blocking security scan thresholds per policy, investigate the flaky test, extend artifact retention or promote packages to a registry, and add deployment and rollback instructions.

During re-verification, the team runs merge request and release branch pipelines, confirms scan reports properly block violations, compares retry history, downloads artifacts to verify checksums, and walks through the handoff guide. Only once evidence exists for every criterion do they close the findings and confirm the pipeline meets handoff needs.

## Self-Check Questions

1. Why is a `success` pipeline status insufficient to conclude a release is ready for handoff?
2. When a job takes a long time, how do you distinguish runner wait time from script execution time?
3. Why should failed initial attempts be recorded even when a job succeeds on retry?
4. How do cache and artifacts differ in packaging and release workflows?
5. What information do handoff recipients need to trace an artifact back to the commit and pipeline that produced it?
6. When editing `rules`, which pipeline types should be checked to avoid accidentally skipping mandatory checks?
7. Does a deployment job having `environment` and `resource_group` prove production is protected? What additional settings and evidence must be verified?

When answering, cite a concrete pipeline run, job status, report, or corresponding artifact along with handoff criteria. The purpose of a review is to turn execution history into evidence that improves the pipeline and enables the receiving team to continue operating safely and traceably.
