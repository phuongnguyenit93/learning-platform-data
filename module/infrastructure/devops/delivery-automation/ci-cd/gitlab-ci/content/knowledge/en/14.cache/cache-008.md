# Invalidating Caches When Stale Data Causes Incorrect Results

Cache speeds up GitLab CI/CD pipelines by reusing data from previous runs, such as downloaded packages, dependencies, or intermediate compilation data. However, caches can become stale or incompatible with the current environment. When jobs continue using old data, build or test results can be wrong, failures become hard to reproduce, or pipelines behave differently between local machines and runners.

This lesson belongs to the **Cache** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also need to manage artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely. This lesson focuses on recognizing stale cache data and invalidating caches at the right scope so jobs regenerate required data.

## Objectives

After this lesson, you will be able to:

- Recognize signs that stale cache data is altering build or test results.
- Distinguish caches from artifacts and mandatory output data that must be exact.
- Design cache keys based on dependency lockfiles and execution environments.
- Invalidate caches by changing keys, updating version prefixes, or clearing project caches.
- Use fallback keys and cache policies intentionally.
- Investigate differences between local runner caches and distributed caches.
- Keep caches within appropriate trust boundaries so stale or untrusted data cannot affect release jobs.

## 1. How Does Cache Work?

Cache is data saved by GitLab Runner so other jobs or future runs can reuse it. In job configuration, `cache:paths` specifies files/directories to save; `cache:key` determines which cache group is restored.

Simple cache lifecycle:

1. The Runner picks up the job and restores a matching cache if one exists.
2. The job runs `before_script` and `script`, using or updating data in the workspace.
3. Based on `cache:policy`, the Runner may upload a new cache after the job.
4. Another job with the same key can restore that data if the cache remains available and the Runner has access.

Example caching npm's directory:

```yaml
test_app:
  image: node:22-alpine
  cache:
    key: "npm-$CI_COMMIT_REF_SLUG"
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

Here, `.npm/` holds npm's package cache data. If the job runs again on the same ref and the Runner has the corresponding cache, npm can reuse downloaded packages instead of pulling everything over the network.

Cache is a best-effort performance optimization. Jobs must execute properly even when the cache does not exist, is deleted, or fails to restore. Never rely on cache as the sole source for a mandatory output file or a release package that must be preserved accurately.

## 2. How Can Stale Cache Data Cause Wrong Results?

Cache has no built-in understanding of the contents inside cached directories. If the key does not reflect inputs that affect the data, a job can restore contents produced from an older configuration or environment.

Common scenarios:

| Change | What Stale Cache Can Cause |
| --- | --- |
| `package-lock.json` changes while key uses only branch name | Package cache or dependency data no longer matches the new lockfile |
| Upgrading Node.js, Python, Java, or compiler without changing key | Native modules, bytecode, or compiled outputs built by old runtime/compiler |
| Changing OS, CPU architecture, or base image | Cache contains binaries incompatible with the new environment |
| Changing build configuration variables or feature flags | Intermediate outputs reflect the old configuration |
| Cache written by an untrusted job | Trusted job may restore altered or poisoned data |
| Multiple jobs writing to the same cache key | Jobs can overwrite each other's caches, producing inconsistent contents |

Example: a project upgrades from Node.js 20 to Node.js 22 while keeping the cache key `node-modules-main`. Some packages with native bindings were installed or compiled against the previous runtime/ABI. Subsequent jobs restore the stale cache and may fail when importing modules or running tests. Clearing the cache once provides temporary relief, but unless the key includes the runtime version, stale caches can reappear.

## 3. Identifying Issues Truly Caused by Cache

Not every flaky failure is a cache problem. Before clearing caches, compare the failing run against a clean run and inspect the job's inputs.

Notable warning signs:

- A job fails after restoring a cache yet succeeds when run without a cache.
- The failure vanishes after changing the cache key or clearing the cache, then returns once the cache is populated again.
- Logs show dependencies or intermediate files originating from an older version.
- Two runners executing the same commit produce different outcomes due to differing local caches or environments.
- The cache archive contains files no longer generated by the current build process.

Verification workflow:

1. Record the commit, branch, runner, image/runtime version, and cache key of the failing job.
2. Inspect cache restoration logs to see whether the Runner downloaded a cache.
3. Test running the job with a new key or temporarily disable `cache` to perform a clean run.
4. Compare results, dependency trees, and output files between the clean run and the cached run.
5. If the clean run succeeds, fix the key or cache scope to prevent reusing incompatible data.
6. If the failure persists, continue investigating source code, dependencies, runners, and execution environment.

Do not wipe all caches immediately upon seeing a single test failure. Identify the relevant cache key and paths first to avoid slowing down unaffected jobs.

## 4. Creating Cache Keys That Reflect Inputs

The cache key dictates what data is restored. A key that is too generic can cause jobs to use stale caches after dependencies or environments change.

### Using `cache:key:files`

GitLab supports deriving keys from the contents of specified files via `cache:key:files`. When file contents change, the key is recomputed and the job switches to a different cache namespace.

Example with npm:

```yaml
test_app:
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-v1"
      files:
        - package-lock.json
    paths:
      - .npm/
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

The key combines prefix `npm-node22-v1` with a content fingerprint of `package-lock.json`. When the lockfile changes, the cache key changes as well. When upgrading Node.js or retiring an old cache namespace, update the prefix—for example, `npm-node24-v1`.

You can pass multiple input files when they jointly determine cache contents. For example, a Python cache might depend on both the dependency lockfile and the project runtime config file:

```yaml
python_tests:
  image: python:3.12
  cache:
    key:
      prefix: "pip-py312-v2"
      files:
        - requirements.lock
        - pyproject.toml
    paths:
      - .cache/pip/
  script:
    - pip install --cache-dir .cache/pip -r requirements.lock
    - pytest
```

This example assumes the project uses `requirements.lock` as the dependency lockfile and `pyproject.toml` contains environment-affecting configuration. Include only files that actually determine cache contents in the key. If dependencies are locked in another file, use your project's actual lockfile.

### Incorporating Runtime or Environment into the Prefix

Dependency lockfiles do not necessarily reflect every factor influencing cached contents. If a cache holds binaries, native modules, or runtime-dependent outputs, include runtime/OS/architecture in the prefix or key:

```yaml
cache:
  key:
    prefix: "native-linux-amd64-node22-v3"
    files:
      - package-lock.json
  paths:
    - .npm/
```

When changing the base image, architecture, or compiler, update the prefix to avoid restoring data produced in an incompatible environment. The prefix should capture genuinely impactful factors without stuffing every pipeline variable into the key.

## 5. Invalidating Cache by Changing the Key

Changing the key is an intentional way to stop using an old cache namespace. It is usually clearer and more controlled than clearing all caches.

Example old key:

```yaml
cache:
  key: "frontend-deps-v1-$CI_COMMIT_REF_SLUG"
  paths:
    - frontend/.npm/
```

Once you discover the old cache is no longer valid, bump the version prefix:

```yaml
cache:
  key: "frontend-deps-v2-$CI_COMMIT_REF_SLUG"
  paths:
    - frontend/.npm/
```

Jobs using the new key will not restore caches stored under the old key. The old cache may remain in storage until cleanup policies remove it, but pipelines no longer reference that namespace.

Version-based key changes are appropriate when:

- The structure of cached data changes.
- Runtime, compiler, or base image changes.
- An old cache is corrupted or holds invalid contents.
- You need to separate caches between two workload types or trust boundaries.

Do not bump the version prefix on every commit unnecessarily. That defeats cache reuse and spawns unneeded namespaces. Change the key only when an input meaningful to cache validity changes.

## 6. Clearing Project Caches When Needed

When a cache is corrupted or the currently active namespace must be retired immediately, maintainers can use the project's clear cache action in the GitLab UI. Button names and locations vary slightly by UI version, typically found under pipelines or CI/CD settings.

GitLab's **Clear runner caches** action increments the cache index used by subsequent runs, forcing jobs onto a new cache namespace. Old cache objects in local/distributed storage may still exist until the runner or storage backend cleans them up; the goal of the action is to stop pipelines from referencing stale caches.

Before clearing caches:

1. Identify the affected project and cache keys.
2. Notify the team if clearing caches may temporarily slow down multiple pipelines.
3. Perform the action on the properly scoped project.
4. Re-run the job and confirm a fresh cache is created.
5. If the root cause was a poorly designed key, fix the key so the problem does not recur.

Clearing caches is a recovery measure. If the key still fails to reflect dependencies or runtime, a bad cache can be recreated and trigger the issue again.

## 7. Fallback Keys Can Bring Back Stale Caches

GitLab supports `fallback_keys` so jobs attempt to restore caches from backup keys when the primary key misses. While helpful for seeding from a shared cache, it can also cause a job to restore older data than intended.

Example:

```yaml
frontend_tests:
  cache:
    key: "frontend-$CI_COMMIT_REF_SLUG"
    fallback_keys:
      - "frontend-$CI_DEFAULT_BRANCH"
      - "frontend-common"
    paths:
      - frontend/.npm/
  script:
    - npm ci --prefix frontend --cache frontend/.npm --prefer-offline
    - npm test --prefix frontend
```

If a branch cache does not exist yet, the Runner can try the default branch cache and then the common cache. This can speed up installation, but it is only safe when cached contents can be verified and reused with current dependencies.

If a fallback cache contains compiled outputs or binary libraries tied to a branch/runtime, using a backup cache can introduce incompatible data into the job. Where strict correctness is required, omit fallbacks or restrict them to package download caches with integrity verification.

After updating a primary key, review `fallback_keys` as well. If fallbacks still point to the old namespace, jobs may continue restoring the very data you intended to retire.

## 8. Choosing `cache:policy` to Control Cache-Writing Jobs

`cache:policy` specifies whether a job only downloads the cache, only uploads it, or does both:

| Policy | Behavior | When to Use |
| --- | --- | --- |
| `pull-push` | Downloads cache before job and uploads cache after job; this is the default | A single job that both uses and updates the cache |
| `pull` | Only downloads cache; does not upload changes | Multiple jobs reading the same cache and wanting to avoid overwriting each other |
| `push` | Skips downloading before job; only uploads after job | A job dedicated to creating/refreshing the cache |

Example separating a cache-warming job from read-only test jobs:

```yaml
stages:
  - prepare
  - test

warm_npm_cache:
  stage: prepare
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-v2"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: push
  script:
    - npm ci --cache .npm --prefer-offline

unit_tests:
  stage: test
  image: node:22-alpine
  cache:
    key:
      prefix: "npm-node22-v2"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm --prefer-offline
    - npm test
```

`warm_npm_cache` builds and uploads the cache. `unit_tests` restores the cache without uploading back, preventing multiple jobs from writing to the same key. The test job still runs `npm ci`, so dependency correctness never relies on cache availability.

If multiple jobs use `pull-push` on the same key in parallel, whichever finishes later can overwrite the cache created by an earlier job. Use one writer job and set the rest to `pull`, or separate keys if cache contents differ.

## 9. Never Cache Deliverables Needed as Artifacts

Caches and artifacts serve different purposes. When stale data can corrupt results, mistakenly placing build outputs in cache makes troubleshooting significantly harder.

| Data | Appropriate Mechanism | Reason |
| --- | --- | --- |
| Downloaded packages from npm/pip/Maven | Cache | Regenerable; used for speed optimization |
| `dist/` needed from build to deploy | Artifact | Output belonging to a specific pipeline/commit |
| Release packages to download or retain by release lifecycle | Artifact or package/container registry | Requires explicit identification and traceability |
| JUnit/Cobertura/Code Quality reports | `artifacts:reports` and optionally `paths` | GitLab needs to parse reports and may retain raw files |
| Temporary files or compiler outputs not safely regenerable | Consider artifact or regenerate | Should not rely on a cache that can be lost or stale |

For example: never cache `dist/` and assume it represents a verified build. If a deploy job requires the exact output from a tested commit, upload `dist/` as an artifact and declare `needs` to receive the artifact from the build job. Cache can still be used separately for package manager or compiler caches to speed up generating that output.

## 10. Caches and Trust Boundaries

Caches can be shared among jobs with the same key and runner storage. If an untrusted job can write a cache that a trusted release job restores, the cache can become a data-poisoning vector.

Principles:

- Never share caches between untrusted workloads and production-privileged workloads if cache contents can influence execution.
- Use separate keys/prefixes for protected and unprotected workloads when isolating trust boundaries.
- GitLab isolates caches for protected and non-protected refs by default under its cache policy. Never enable `cache:unprotect: true` without evaluating cross-group cache-sharing risks.
- Never cache secrets, home directories, or credential helpers.
- For executable data such as binaries/native modules, accept caches only from trusted sources and bind keys to runtime/toolchain.
- Treat cached data as untrusted until verified or regenerated.

Example separating cache by ref group and runtime:

```yaml
cache:
  key:
    prefix: "trusted-node22-v3"
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
```

Never share a `trusted` prefix with jobs executing unapproved code. The key name itself is not an authorization control; combine it with runner scope, protected refs, GitLab cache settings, and project permissions.

## 11. Local Caches and Distributed Caches

Runners can store caches in local storage on the runner host or use a distributed cache configured on a backend like object storage. This determines whether a job restores a cache when scheduled onto another runner.

- **Local cache:** data sits on the runner machine. Jobs running on another runner will not see the cache unless a sharing mechanism exists.
- **Distributed cache:** runners upload/download caches from a shared backend. Multiple runners can access the same cache key per configuration.

If a job succeeds on runner A yet another job on runner B misses the cache, the cache key is not necessarily wrong. The two runners may not share storage or may have differing distributed cache configurations. Inspect restore/upload logs and runner configs before changing keys.

When clearing caches, understand where caches live. A GitLab action can invalidate keys for upcoming pipelines without immediately deleting physical objects in local or remote storage. Reclaiming disk space may depend on runner/backend cleanup policies.

## 12. Safe Cache Refresh Workflow

Once stale cache is identified as the root cause, follow this workflow:

1. **Isolate:** identify the affected project, job, cache key, paths, and runner/backend in use.
2. **Confirm:** run once without cache or with a new key to compare outcomes.
3. **Identify inputs:** list lockfiles, runtime, compiler, image, and configurations affecting cache contents.
4. **Fix the key:** use `cache:key:files` for dependency lockfiles and prefixes/versions for runtimes or cache layout changes.
5. **Audit fallbacks:** ensure `fallback_keys` do not pull back an obsolete namespace.
6. **Control writes:** pick `pull`, `push`, or `pull-push` to prevent multiple jobs overwriting a shared cache.
7. **Clear cache if necessary:** use the project's clear cache action when the current cache must be invalidated immediately.
8. **Verify:** run the pipeline, check restore/upload logs, and confirm the fresh cache is created and results are accurate.
9. **Monitor:** observe several subsequent pipelines to confirm the issue does not return.

Avoid changing the key, clearing caches, and switching runners all at once unless necessary. Making one change at a time pinpoints what actually resolved the issue.

## 13. Common Scenarios

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Build fails after runtime upgrade | Cache contains modules/binaries from old runtime | Add runtime version to prefix and refresh cache |
| Dependencies mismatch lockfile | Key is not based on lockfile or cache holds old install folder | Use `key:files` on lockfile; install via reproducible mode such as `npm ci` |
| Clean run passes while cached run fails | Stale or corrupted cache archive | Create a new key, check cache path, and upload a clean cache |
| Job on another runner misses cache | Local cache, no distributed cache, or unshared backend | Check runner and cache backend configuration |
| Stale cache still restored after key change | `fallback_keys` still point to old key | Review and update fallback keys |
| Multiple cache writers yield inconsistent results | Same key with differing updated contents | Use one `push` job and `pull` for others, or split keys |
| Error returns after clearing cache | Key still omits inputs or job writes bad cache again | Fix key/policy design rather than merely clearing cache |
| Cache from untrusted branch affects release job | Cache shared across trust boundary | Split keys/pools, preserve protected cache isolation, and check runner permissions |

## Completion Checklist

- [ ] Can explain how cache keys decide which data gets restored.
- [ ] Can recognize stale caches caused by lockfile, runtime, compiler, or environment changes.
- [ ] Know how to use `cache:key:files` and prefixes so keys reflect inputs.
- [ ] Know how to invalidate caches via versioned keys or the project clear cache action.
- [ ] Audit `fallback_keys` to avoid restoring obsolete caches.
- [ ] Select `pull`, `push`, and `pull-push` based on job roles.
- [ ] Distinguish caches from artifacts and never use cache for mandatory release outputs.
- [ ] Verify local/distributed caches and protected/unprotected boundaries.
- [ ] Confirm outcomes with a clean run and subsequent pipelines.

When keys are designed around actual inputs and old namespaces are properly invalidated, you can leverage caching for speed while keeping build and test results reproducible and trustworthy.
