# Stale Cache, Not Shared Across Runners, or Overwritten

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners design pipelines with `.gitlab-ci.yml`, organize jobs and stages, configure runners, and automate building, testing, packaging, and deploying. Caching helps jobs reuse previously downloaded or computed data to cut execution time. However, caches can hold stale data, exist on only one runner, or be overwritten by another job. This lesson teaches you how to identify and resolve those three classes of issues so pipelines remain reliable.

## 1. Understanding How GitLab CI Uses Cache

When a job starts, GitLab Runner uses the cache key to look up a matching cache, downloads it if found, and extracts the declared paths. After the script finishes, the runner may archive and upload a new cache depending on `cache:policy`. Therefore, cache is a best-effort acceleration mechanism: jobs must still run correctly even when a cache does not exist yet, fails to download, or is deleted.

Three attributes govern how cache is used:

| Attribute | Role | Question to check |
|---|---|---|
| `key` | Identifies the cache group a job reads and writes | Which inputs make the cache stale? |
| `paths` | Specifies directories or files included in the cache | Do the paths exist and sit inside the project directory? |
| `policy` | Decides whether a job downloads cache, uploads it, or both | Which jobs should be allowed to update a shared cache? |

Cache and artifacts serve two different purposes. Cache primarily reuses data across runs to speed things up, such as npm or Maven caches. Artifacts store exact outputs required by later jobs, such as build packages, test reports, or release files. If a deploy job needs the exact package produced by a build job, pass that package via `artifacts` and `needs`/`dependencies` per pipeline design; do not rely on cache to hand off mandatory outputs.

## 2. Identifying Symptoms and Root Causes

### Stale cache used even though source changed

A common cause is a static cache key, such as `key: npm-cache`, while dependencies in `package-lock.json` can change. The Runner still finds the cache under the old key and reuses outdated data.

Choose keys based on files describing dependency versions. For npm, that is typically `package-lock.json`; for Yarn or pnpm, use the corresponding lockfile. If the cache also depends on runtime version, include that version in the prefix so a Node.js major version change creates a fresh cache as well.

### Job sometimes gets cache, sometimes redownloads from scratch

Runners may store cache on local disk. If two jobs are scheduled onto two different runner hosts, the second runner cannot see the cache created by the first runner. This often happens with autoscaling runner pools, containerized or Kubernetes runners, or environments with multiple independent runners.

Inspect the actual runners that picked up the jobs, runner tags, cache download logs, and storage configuration. If runners must share caches, an administrator must configure distributed cache on the runners, typically via object storage such as S3, Google Cloud Storage, or Azure Blob Storage. Runners must point to the same backend with appropriate access permissions. Setting the same `cache:key` in `.gitlab-ci.yml` alone does not create a shared cache store.

### Cache replaced or results vary between jobs

When multiple jobs share one key and all have upload permission, each job can archive and write to that cache. A job finishing later can replace content created by an earlier job. If jobs archive different sets of paths under the same key, the final cache can lack data another job expects.

Check whether all jobs share the same cache key, `paths`, and `policy`. For a shared cache, designate one job to update the cache; consuming jobs should only download cache using `policy: pull`. If two job groups genuinely need different cache contents, separate keys by purpose or job. Splitting keys reduces cache sharing, yet gives each group a clear data lifecycle.

## 3. Designing Keys to Prevent Stale Cache

The example below uses npm. The cache stores the package download directory `.npm/`, while `package-lock.json` governs dependency versions. The `npm-node22` prefix isolates the cache by tool and Node.js version.

~~~yaml
stages:
  - prepare
  - test

install_dependencies:
  stage: prepare
  image: node:22
  cache:
    key:
      prefix: npm-node22
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22
  cache:
    key:
      prefix: npm-node22
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
~~~

GitLab computes the key from the contents of files listed in `key:files`. When the lockfile changes, the key changes and the job stops reusing a cache built for older dependencies. `prefix` adds context such as tool name or runtime version. If the project changes how cache is structured or wants to proactively invalidate old caches, you can bump the prefix, for instance from `npm-node22` to `npm-node22-v2`.

In this example, `install_dependencies` uses `pull-push` to download existing cache and update it after installation. `unit_tests` uses `pull`, downloading only and never overwriting shared content. This role split keeps jobs within the same pipeline from racing to upload to the same key. If multiple pipelines run concurrently and write to the same key, they can still replace each other's cache; in that case consider scoping keys by branch or job group. Using a key containing `CI_PIPELINE_ID` isolates caches between pipelines, but also reduces cache reuse across separate runs.

Key selection notes:

- Include lockfiles or input files determining dependency versions in `key:files`; do not use a static key for data that varies with dependencies.
- Include runtime or tool versions in `prefix` if caches are incompatible across those versions.
- Use separate keys for distinct path sets or data types. Do not combine npm cache, Maven cache, and build directories under one key simply because they belong to one project.
- Never put tokens, passwords, `.env` files, or credentials into cache. Caches can be reused across many jobs depending on project configuration and access permissions.
- Cache only reproducible data. If the cache is lost, the job must still be able to install or regenerate needed data.

## 4. Handling Caches Not Shared Across Runners

First, determine whether the pipeline actually needs to share caches across multiple runners. If jobs always run on the same stable runner, local cache may suffice. If jobs can run on any runner in a pool, a shared cache backend is required.

Verification steps:

1. Open the job logs and look for lines showing the runner checking the key, downloading cache, extracting cache, or uploading cache. Record the key and cache download outcome for each run.
2. Compare the runner executing a cache-hit job with the runner executing a cache-miss job. Check runner IDs, tags, executors, and whether runners are recreated or replaced between jobs.
3. Check `cache:paths`. Paths must match the project working directory and must exist before the runner archives the cache.
4. When using multiple runners, ask an administrator to inspect distributed cache settings in GitLab Runner configuration. Verify backend type, bucket/container, endpoint, read/write permissions, and how runners access the backend.
5. Rerun the pipeline once storage configuration is confirmed. Compare cache download logs on two different runners to verify cache is genuinely shared.

For example, if runner A uploads cache successfully yet runner B repeatedly reports cache not found, changing `key` in `.gitlab-ci.yml` usually will not fix the cause. You must verify where each runner stores cache. With local-cache runners, two machines can compute the same key yet still have two separate data stores.

## 5. Handling Overwritten Caches

List all jobs sharing the same key and inspect which ones use `policy: pull-push` or `policy: push`. If multiple independent jobs update the same cache, choose one job as the writer and set the rest as readers (`pull`). The example in the previous section applies this pattern to npm cache.

If each job produces distinct data, split the key to avoid overwrites. Example:

~~~yaml
cache:
  key: "maven-$CI_COMMIT_REF_SLUG-$CI_JOB_NAME"
  paths:
    - .m2/repository/
  policy: pull-push
~~~

This key separates caches by branch and job name. Use this approach only when jobs need separate cache areas; if jobs can reuse the same dependency store, keep a shared key and restrict which job uploads. When using variables in keys, inspect actual variable values in real pipelines to ensure jobs meant to share actually generate the same key.

For build outputs that must be passed intact to later jobs, switch to artifacts instead of trying to synchronize cache. For example, a build job can declare `artifacts:paths` for `dist/`, while a deploy job receives artifacts via `needs`. This clarifies which output belongs to the current pipeline and avoids depending on cache state from a previous run.

## 6. Log-Based Diagnostic Workflow

When cache behaves unexpectedly, check in the following order to isolate the cause:

| Step | Signal to look for | Remediation direction |
|---|---|---|
| 1. Key | Logs show different keys across jobs or pipelines despite identical inputs | Check `key`, `prefix`, environment variables, and lockfiles |
| 2. Cache hit/miss | Runner cannot find cache or fails to extract it | Check whether cache was uploaded, backend, and access permissions |
| 3. Paths | Directory does not exist or sits outside workspace | Fix `cache:paths` and ensure script creates the expected directory |
| 4. Policy | Consumer job uploads cache or producer job uses `pull` only | Assign writer/reader roles with `pull-push` and `pull` |
| 5. Runner | Cache appears only on one runner | Check distributed cache and runner configuration |
| 6. Overwrites | Multiple jobs upload to the same key | Designate a single writer or split keys by stored data |

You can temporarily add diagnostic commands to a job to confirm the cache directory exists before finishing:

~~~yaml
script:
  - npm ci --cache .npm --prefer-offline
  - if [ -d .npm ]; then du -sh .npm; else echo "Cache directory .npm is missing"; fi
  - npm test
~~~

This command only shows whether the directory exists and its size; runner logs remain the source to check whether cache downloaded or uploaded successfully. After identifying the cause, remove temporary diagnostic commands if they no longer serve operational needs.

## 7. Refreshing Cache in a Controlled Manner

Once a cache is confirmed stale, prefer changing the key by updating the lockfile or bumping the prefix version. This creates a new cache with a clear identity while keeping the old cache around for comparison if needed. If the existing cache must be cleared, someone with appropriate permissions can use the project's clear cache action or runner administrative mechanisms per organizational procedures.

Do not clear cache simply because a job runs slowly. Before refreshing, verify cache key, runner, paths, and upload logs. If the root cause is runners not sharing a backend, clearing cache only causes runners to continue creating separate local caches. If the root cause is multiple jobs writing to one key, clearing cache will not prevent overwrites in the next pipeline.

After refreshing, run the pipeline through at least two passes: the first creates the new cache and the next confirms the cache is downloaded. If the pipeline uses multiple runners, observe logs across different runners to verify the sharing scope matches the design.

## 8. Practice Scenario

A Node.js pipeline has two jobs, `install_dependencies` and `unit_tests`. Both use key `npm-cache`, store `.npm/`, and have `policy: pull-push`. When two pipelines run close together, logs show one job uploading cache and the other job also uploading to the same key. Afterward, run durations and cache contents fluctuate across runs.

Handle it with these steps:

1. Replace the static key with a key computed from `package-lock.json` and a prefix containing the Node.js version.
2. Keep `pull-push` on the install job chosen as writer; switch `unit_tests` to `pull`.
3. Confirm both jobs share the same `paths` and compute the same key when sharing cache.
4. Inspect upload and download logs across two consecutive pipeline runs.
5. If the two runs execute on different runners, verify distributed cache. If only local cache exists, ask administrators to configure a shared backend or adjust job distribution accordingly.

The expected outcome is that lockfile changes produce a new cache key, the test job only reads prepared cache, and runners access the same cache once a shared backend is properly configured. The pipeline must still install and pass tests on a cache miss.

## 9. Pre-Production Configuration Checklist

- [ ] Cache key changes when lockfiles or dependency-determining inputs change.
- [ ] Prefix reflects runtime/tool versions if they affect compatibility.
- [ ] `paths` points to reproducible data located inside the project workspace.
- [ ] Jobs have clear roles: writers use `pull-push`, readers use `pull`.
- [ ] Runners that need to share cache use a configured and authorized distributed cache backend.
- [ ] Cache contains no secrets or data requiring guaranteed accurate handoff.
- [ ] Artifacts are used for build outputs, reports, and release packages required by later jobs.
- [ ] Pipeline still works correctly when the cache is empty or cannot be downloaded.

Good cache design speeds up GitLab CI/CD pipelines while preserving repeatability. When troubleshooting, trace `key`, `paths`, `policy`, and runners to pinpoint the failure; then verify across consecutive pipeline logs.
