# Monitoring Compute Quotas, Storage, and Runner Costs

## Objectives

After this lesson, you will be able to track GitLab CI/CD compute and storage usage, distinguish plan quotas from runner capacity, and identify which components drive costs. You will know how to measure job durations, monitor repository/artifact/package/container image storage, set retention policies, forecast demand, and pick optimizations while preserving the data needed for testing, releases, and rollbacks.

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module, where you practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, and runners to building, testing, packaging, and deploying. Monitoring quotas helps teams avoid running out of compute minutes mid-cycle, overloading runners, encountering unexpected storage spikes, or exceeding self-managed infrastructure budgets.

## Three Resource Groups to Monitor

Pipeline costs typically come from three distinct areas:

1. **Compute:** job execution time on runners counted against quotas or billing, CPU/memory/network consumed by runners, and self-managed runner machine costs.
2. **Storage:** repositories, Git LFS, job artifacts, package registries, container registries, logs, and other data stored in GitLab or object storage.
3. **Runner capacity:** online runner count, concurrency, autoscaling, job queue wait times, and idle machine time.

These three areas are interconnected yet not interchangeable. Adding runners reduces queue wait time but raises machine costs. Shortening `expire_in` reduces artifact storage but can delete data needed for rollbacks. Cutting job counts lowers compute usage yet may skip essential quality checks.

## Distinguishing Compute Minutes from Runner Capacity

GitLab-hosted runners and self-managed runners have different quota and cost models:

| Runner type | Compute quota | Costs to track |
| --- | --- | --- |
| GitLab-hosted runners | Jobs may consume compute minutes per your plan tier and current GitLab policy. | Quota usage, concurrency caps, overage charges if applicable on your plan. |
| Self-managed runners | Typically do not consume GitLab-hosted compute minutes in the same manner. | VMs/instances, CPU, RAM, disk, network, autoscaling, storage, operations, and idle time. |
| Cloud- or third-party-managed runners | Depends on integration and service contract. | Compute fees, egress, disk, registry/cache charges, and supporting services at that provider. |

Do not apply a single unit price or quota limit across all projects. Quotas depend on GitLab.com vs. self-managed instances, subscriptions, runner types, namespace usage, and current policies. Check the Usage/Quotas page and billing details for your specific namespace before budgeting.

### Total Runner Time Differs from Pipeline Elapsed Time

Suppose four jobs run in parallel, each executing for 5 minutes. If they receive runners simultaneously, the pipeline finishes in roughly 5 minutes plus orchestration overhead, yet total job time is 20 runner-minutes.

```mermaid
flowchart TD
    A[Pipeline starts] --> B[Job A: 5 minutes]
    A --> C[Job B: 5 minutes]
    A --> D[Job C: 5 minutes]
    A --> E[Job D: 5 minutes]
    B --> F[Pipeline finishes]
    C --> F
    D --> F
    E --> F
```

Parallel execution shortens user wait time without eliminating total execution work. When quotas are billed by job duration, concurrent jobs still consume total compute greater than pipeline wall-clock elapsed time.

On self-managed runners, high concurrency can increase CPU/RAM utilization and cause resource contention. Monitor job duration, runner utilization, and pipeline elapsed time together so optimizing one metric does not degrade another.

## Tracking Compute Usage and Quotas

In GitLab, open **Usage quotas** or the resource usage page for your project, group, or namespace depending on your version and access permissions. Check:

- Compute minutes consumed in the current billing/quota cycle.
- Remaining allowance and cycle reset date.
- Projects or groups consuming the most compute.
- Jobs/pipelines with unusual usage spikes.
- Runner types executing jobs.
- Concurrency caps and pending job backlogs.

On GitLab self-managed, administrators may also need to inspect instance configuration, runner fleets, and internal billing systems. The Usage Quotas page may not display the same layout or features as GitLab.com across every tier and version.

### Measuring by Pipeline and Job

The Jobs API provides `duration`, `queued_duration`, `status`, `stage`, and runner details for each job. Use these metrics to pinpoint which projects/jobs consume the most execution time and which only sit waiting on runners.

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${GITLAB_READ_API_TOKEN}" \
  "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}/pipelines/${CI_PIPELINE_ID}/jobs?include_retried=true&per_page=100" \
  --output jobs.json

jq -r '.[] | [
  .name,
  .status,
  (.duration // ""),
  (.queued_duration // ""),
  (.runner.description // "-"),
  ((.runner.tag_list // []) | join(","))
] | @tsv' jobs.json
```

Read-API tokens must have minimal permissions, be stored in appropriate CI/CD variables, and never be printed in logs. Never expose this token to pipelines from forks or unreviewed code. For pipelines spanning multiple result pages, follow pagination; keep `include_retried=true` if you want to account for retry attempts.

To spot trends, aggregate daily/weekly and group by project, pipeline source, branch, runner tag, and job type. Track P50/P95 instead of averages alone, since a handful of long jobs or heavy retries can drive total usage up sharply.

## Estimating Self-Managed Runner Costs

For self-managed runners, account for both active compute and provisioned idle capacity. A simple estimate is:

\[
C_{compute} = \sum_i (vCPU_i \times hours_i \times rate_i)
\]

\[
C_{memory} = \sum_i (GiB_i \times hours_i \times memory\_rate_i)
\]

This is a cost-attribution model, not a universal cloud billing formula. Actual bills depend on instance types, discounts, reserved capacity, autoscaling, disks, network egress, regions, and operational overhead.

Line items to include in your tracking sheet:

- Runner VMs or nodes, including idle hours.
- Provisioned CPU/RAM and disk.
- Autoscaling controllers and runner startup overhead.
- Self-managed object storage for caches and artifacts.
- Network egress from pulling images, downloading dependencies, or uploading artifacts.
- Container registry and package storage.
- OS maintenance, runner upgrades, monitoring, and on-call operations.

If runners stay online 24/7 while jobs run mostly during business hours, idle costs can be substantial. Autoscaling or ephemeral runners reduce idle waste, though startup times, image pulls, and minimum node counts must still be factored in.

## Tracking Storage by Data Category

Do not lump all storage into a single number. Break it down by category:

| Component | Example data | What to watch |
| --- | --- | --- |
| Repository | Git objects, branches, tags, history | Repository size, large binaries, accidentally committed files, rapid history growth. |
| Git LFS | Binaries managed via LFS | Total object size and growth per version. |
| Job artifacts | Build outputs, test reports, temporary packages, logs | Artifact count, size, retention period, and pinned/kept artifacts. |
| Package Registry | Generic packages, Maven/npm packages | Old versions, duplicate packages, retention, and access permissions. |
| Container Registry | Images and layers | Unused image tags, duplicate layers, cleanup policies, and pinned digests. |
| Cache | Dependency caches, build caches | Size, key churn, hit/miss rates, TTL, and object storage costs. |
| Uploads/other project data | File uploads, wikis, snippets, or auxiliary data | Storage policies and actual project demand. |

Storage quotas and storage billing may not count the exact same datasets. Caches might live in separate object storage and not count the same way as project repository/package quotas; runner disks are another separate resource. Verify your instance's exact measurement source and accounting rules rather than inferring from a single directory size.

## Measuring Project Storage via API

The Projects API can return storage statistics when requested with `statistics=true` by an authorized caller:

```sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: ${GITLAB_READ_API_TOKEN}" \
  "${CI_API_V4_URL}/projects/${CI_PROJECT_ID}?statistics=true" \
  --output project.json

jq '.statistics | {
  repository_size,
  lfs_objects_size,
  job_artifacts_size,
  packages_size,
  container_registry_size,
  uploads_size,
  wiki_size,
  snippets_size
}' project.json
```

Returned statistics fields vary by GitLab version, tier, enabled features, and calculation freshness. Some fields may be omitted or updated asynchronously. Consult your instance's API documentation and compare against the Usage Quotas page to understand exact coverage.

Do not call this API in every CI job just to measure storage. Collect metrics on a schedule from an administrative job or monitoring system with read permissions, storing historical samples to analyze growth.

## Managing Artifacts with Retention Policies

Artifacts hold data needed by downstream jobs, debugging, and releases. Keeping every artifact indefinitely causes storage to balloon; deleting them too early breaks promotion and rollback.

Example setting different expiration windows for build outputs and test reports:

```yaml
build:
  stage: build
  script:
    - ./ci/build.sh
  artifacts:
    name: "build-$CI_COMMIT_SHORT_SHA"
    paths:
      - dist/
    expire_in: 7 days

test:
  stage: test
  script:
    - ./ci/test.sh
  artifacts:
    when: always
    reports:
      junit: reports/junit.xml
    expire_in: 14 days
```

Choose `expire_in` by purpose:

- Temporary branch/merge request artifacts can expire quickly.
- Test reports need enough time for reviews and failure investigations.
- Artifacts used for promotion must survive across the entire approval window.
- Release artifacts must follow organizational retention and support/rollback requirements.

GitLab may have a setting enabled to keep artifacts from the latest pipeline per ref. That setting affects artifact expiration; inspect project settings before predicting how much storage a change to `expire_in` will reclaim.

Avoid storing the same binary across multiple jobs when downstream jobs can download from a single source artifact. Use `needs:artifacts` to pass only required outputs and prevent unnecessary duplication.

## Managing Package Registry and Container Registry

Package and image versions can grow rapidly if every commit publishes new entries. To stay in control:

- Publish packages/images only from policy-approved branches or tags.
- Use immutable versions or commit SHAs for traceability.
- Never overwrite an existing version tag with different contents.
- Configure cleanup policies for unused image tags.
- Retain release versions and digests required for rollback.
- Purge experimental or snapshot packages on a schedule under owner policies.
- Manage package registry retention separately from job artifact retention.

Image cleanup example: retain protected release tags and the newest images per policy; delete old experimental tags after verifying no active deployments reference them. Never delete an image solely by age without confirming its digest is not used in staging, production, or rollback plans.

The Package Registry may not offer identical automated cleanup policies across all package formats. For formats lacking native policies, build controlled API cleanup jobs using allowlists and audit logs of deleted packages.

## Cache: Speeding Up Runs While Controlling Footprint

Cache exists to accelerate runs, not to serve as an artifact archive. Oversized caches, rapidly churning keys, or per-branch caches increase storage consumption and lower hit rates.

```yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push

install_dependencies:
  image: node:22-alpine
  script:
    - npm ci --cache .npm --prefer-offline
```

This example ties the cache key to the lockfile so the cache aligns with dependency resolution. Evaluate `policy` by job role: cache-building jobs can use `pull-push`, while parallel consumers only need `pull` to avoid overwriting the shared cache.

To trim storage while keeping caches effective:

- Cache only dependencies regenerable from manifests/lockfiles.
- Avoid caching `node_modules` or build outputs when doing so creates bloated archives or portability issues across runners.
- Key caches by lockfiles and OS/runtime where needed.
- Use separate prefixes per branch or trust boundary when caches should not be shared.
- Configure TTL/cleanup at the object storage backend if supported by your instance.
- Measure hit/miss rates and cache sizes before broadening cache scope.

A cache miss should only make the pipeline slower, never wrong. Never store secrets, credentials, or sole copies of release artifacts in cache.

## Budgeting and Alerting

Set budgets from measured baselines rather than arbitrary caps. You can build a tracking table per project or team:

| Metric | Baseline | Suggested alert thresholds | Action |
| --- | --- | --- | --- |
| Compute minutes | Recent cycle average | 70%, 85%, 95% of quota | Identify projects/jobs driving usage; forecast to reset date. |
| Runner queue P95 | Per runner pool | Exceeds agreed SLO | Inspect capacity, concurrency, tags, and autoscaling. |
| Self-managed runner cost | Monthly baseline | Exceeds monthly budget or forecast | Review idle time, instance sizing, and scale-down schedules. |
| Artifact storage | Per project/group | Rapid growth or nearing quota | Audit retention, duplicate artifacts, and package copies. |
| Container registry | Per project/group | Steady week-over-week growth | Audit image tags, layers, and cleanup policies. |
| Cache storage | Per backend | Cache grows while hit rate drops | Fix keys, TTL, cache scope, or drop ineffective caches. |

The 70/85/95% ratios are internal alerting examples, not GitLab defaults. Adjust thresholds based on cycle length, burn rate, and lead time needed to act.

Simple forecast:

\[
Projected\ usage = Current\ usage + (Average\ daily\ usage \times Days\ remaining)
\]

If projected usage exceeds quota, optimize early or increase allowances before the cycle ends. Do not wait until release pipelines get blocked to react.

## Optimizing Cost per Unit of Value

Do not focus solely on slashing runner minutes. Look at the cost per useful outcome—such as a tested build, a successful release, or a verified merge request.

Commonly effective measures:

- Eliminate duplicate branch and MR pipelines via `workflow:rules`.
- Use `rules:changes` or impact analysis to skip unrelated jobs, while running full validation when scope is uncertain.
- Use DAG `needs` to cut elapsed time while keeping mandatory quality gates.
- Cache dependencies selectively and track hit rates.
- Upload only needed artifacts with purpose-fit retention.
- Shard tests when parallelism shrinks the critical path more than setup overhead.
- Match runner sizes to workloads; avoid assigning large machines to short lint jobs.
- Autoscale self-managed runners on queue demand and scale down when idle.
- Limit unnecessary retries and fix the root causes of flaky tests.

Measure a baseline first and change one factor at a time. An optimization that cuts compute by reducing coverage, letting failures slip through, or breaking rollback capability is a net loss.

## Monthly Review Routine

1. Export compute usage per namespace/project and compare against quotas and the prior period.
2. Rank pipelines/jobs by total duration and retry attempts.
3. Cross-reference queued duration with runner capacity to spot under-provisioned pools.
4. Inspect storage breakdown: repository, LFS, artifacts, packages, and container registry.
5. Identify unreferenced old artifacts, packages, and images.
6. Check cache size, hit rates, and TTLs.
7. Forecast end-of-cycle usage against budgets.
8. Assign owners to cleanup and optimization tasks.
9. Re-verify after changes to confirm quotas, elapsed time, and quality have not regressed.

## Troubleshooting Common Issues

| Symptom | Possible cause | How to investigate and resolve |
| --- | --- | --- |
| Compute quota rises rapidly | Duplicate pipelines, excessive retries, tests running on all refs, or rising job durations. | Query Jobs API, inspect pipeline sources, retries, and top-consuming job groups. |
| Queue grows without compute minutes rising proportionally | Insufficient runner capacity or concurrency. | Inspect pending jobs, runner availability, tags, and autoscaling. |
| Storage grows even though repository barely changes | Growth in artifacts, packages, images, or LFS. | Review storage breakdown and check retention per data category. |
| Changing `expire_in` did not lower storage | Latest artifacts are pinned, cleanup has not run yet, or growth is in another category. | Check project settings, cleanup schedules, and storage categories. |
| Large cache yet pipeline remains slow | Cache misses, key churn, oversized archives, or slow restore. | Measure hit rates and restore duration; narrow paths/keys or drop ineffective caches. |
| Self-managed runners cost too much during quiet hours | Runners stay online 24/7 or autoscaler fails to scale down. | Measure idle time, tune min/max capacity and scaling schedules. |
| Deleting images broke a deployment | An image digest was still referenced by an environment or rollback plan. | Check active deployment references and release inventories before cleanup. |
| Usage API differs from UI | Delayed stats, differing permissions, or mismatched scopes. | Verify update timestamps, tier features, API fields, and namespace scope. |

Before running cleanups, confirm owners and scope. Preserve release artifacts, image digests, SBOMs, and audit data required by organizational policies.

## Hands-on Exercise

1. Open Usage Quotas for your namespace/project and record the compute quota, current usage, and cycle reset date.
2. Fetch the job list of a pipeline via the Jobs API; sum `duration`, `queued_duration`, and retry counts.
3. Compare pipeline elapsed time against total runner time to observe the impact of parallel jobs.
4. Retrieve project statistics via API or the usage page; build a table of repository, LFS, artifacts, packages, and container registry sizes.
5. Set distinct `expire_in` values for build artifacts and test reports; observe the effect after cleanup runs.
6. Inspect old packages/images and configure a cleanup policy in a test project; protect active release digests.
7. Measure cache size and hit rate; test narrowing paths or keying by lockfile.
8. For self-managed runners, estimate compute, memory, disk, network, and idle costs.
9. Forecast usage through the end of the cycle and define alerts at internal thresholds.
10. Implement one optimization and re-measure compute, storage, queues, and pipeline quality to validate results.

Once complete, you will be able to read quota utilization, storage consumption, and runner capacity costs accurately. Tracking each resource group separately, aligning retention with release needs, and optimizing from measured data keep pipelines reliable without wasting compute or losing critical artifacts.
