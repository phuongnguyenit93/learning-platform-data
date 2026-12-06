# Separating Caches for Protected Branches and Untrusted Code

This lesson belongs to the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches hands-on GitLab CI/CD pipeline design with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

GitLab CI/CD caches allow jobs to reuse data between runs, typically downloaded dependencies or regenerable intermediate data. Caches can be shared across multiple jobs and pipelines through cache keys and Runner backends. While this speeds up pipelines, it also introduces a trust boundary: if untrusted code can write to a cache that a release job or protected branch later restores, an attacker can poison data used in a subsequent build.

After this lesson, learners will be able to distinguish protected-ref caches from non-protected-ref caches, design cache keys and fallback keys aligned with trust levels, choose `pull`/`push`/`pull-push` appropriately, handle pipelines from merge requests or forks, and investigate accidental cache sharing or suspected cache poisoning.

## 1. Cache Is Mutable Data

Cache is neither a release artifact nor a trusted repository. GitLab uses cache to reuse regenerable data, such as a package manager's download directory. A job can restore a cache before running scripts and upload a new cache afterward, depending on `cache:policy`.

```mermaid
flowchart TD
    A[Pipeline job] --> B[Compute cache key]
    B --> C[Runner restores cache if present]
    C --> D[Job uses cached data]
    D --> E{Policy allows upload?}
    E -- No --> F[Finish job]
    E -- Yes --> G[Runner uploads cache]
    G --> H[Cache backend stores data]
    H --> I[Another job with matching key restores]
```

Because caches can be overwritten, anything pulled from a cache must be treated as mutable data. If a cache holds binaries, scripts, packages, or configuration files that a job implicitly trusts, anyone able to write to that cache can influence the behavior of jobs that restore it.

### Caches and Artifacts Serve Different Purposes

| Characteristic | Cache | Artifact |
| --- | --- | --- |
| Purpose | Speed up execution by reusing data | Save job output for downloading or passing to another job |
| Source | Cache key and Runner backend | Producer job in the pipeline |
| Availability | Can miss, expire, or be overwritten | Bound to a job/pipeline and subject to retention |
| Correctness | Should not be the sole source of release outputs | Suitable for passing exact outputs across jobs with explicit dependencies |
| Risk | Can be overwritten or poisoned by other jobs with write access to the same cache area | Can be exposed via artifact download permissions or improper retention |

Never use cache as the sole source for deployable binaries. Build outputs within the current pipeline, store them as artifacts, or publish them to a package/container registry with explicit versions/digests.

## 2. Why Separate Caches by Trust Level?

Consider a project with a protected `main` branch and feature branches worked on by many contributors. Pipelines on `main` may run release builds with access to registries or deployment environments. Pipelines from feature branches or merge requests may execute code modified by contributors.

If both pipeline classes share the same cache key and backend, an untrusted job can upload tampered contents. A trusted pipeline later restores that cache and uses its contents as though a trusted job created them.

Risk scenario:

1. A merge request pipeline runs `npm install` and writes contents to the `npm-main` cache key due to a shared key configuration.
2. A job on `main` restores the cache using the same key.
3. Tampered cache contents can alter dependencies, build scripts, or test outcomes.
4. The release job consumes the compromised result and may produce an untrusted package.

This is a form of cache poisoning. An attacker does not necessarily need to read secrets directly from the cache; altering content trusted or executed by a higher-privileged job is sufficient.

### Protected and Non-Protected Caches

GitLab supports separating caches for protected refs and unprotected refs. When this cache isolation feature is enabled, GitLab Runner appends a corresponding suffix to the cache key, typically `-protected` or `-non_protected`. As a result, the two ref groups do not share the same cache object merely because their YAML declares the same base key.

Example with identical declaration:

```yaml
cache:
  key: npm-dependencies
  paths:
    - .npm/
```

When protected cache isolation is active, the effective keys for jobs on protected refs versus non-protected refs differ by their suffixes. Displayed keys may also include a cache index incremented after clear-cache operations.

Check the project's **Use separate caches for protected branches** setting and your GitLab/Runner versions. Do not assume this mechanism is always enabled across every instance or legacy setup. If disabled, the same cache key can be shared across both trust levels; in that case, proactively design keys, policies, and runner permissions to prevent cross-trust sharing.

Protected/non-protected cache isolation is a helpful isolation layer, but it does not replace project permissions, runner protection, controls for fork/MR pipelines, or dependency verification. A cache key is not a content authentication mechanism.

## 3. Identifying Pipeline Trust Boundaries

Not all pipelines in a project share the same trust level. Classify them before choosing caching rules:

| Source or Ref | Typical Trust Level | Caching Principle |
| --- | --- | --- |
| Protected branch such as `main` or `release/*` | Controlled by branch protection workflows and merge permissions | Can use dedicated protected caches; only trusted jobs may write shared caches in this group |
| Internal feature branch | Depends on push permissions and review policy | Use separate non-protected caches per ref or trust group; never share with protected caches |
| Merge request from a fork | May contain externally controlled code | Disallow writing to caches consumed by release pipelines; consider disabling cache or using an isolated cache |
| Merge request from an internal branch | May still contain unreviewed changes | Apply non-protected policies; do not assume trust simply because it is in the same project |
| Protected release tag | Controlled by protected tag policies | Use protected caches and verify refs/tags per release workflows |

The predefined variable `CI_COMMIT_REF_PROTECTED` indicates whether the current ref is protected. You can use it in `rules` to branch job configurations. However, always inspect the actual pipeline type, ref, and GitLab version; do not infer protection status solely from `CI_PIPELINE_SOURCE` or whether the pipeline originates in the same project.

```yaml
show-ref-trust:
  script:
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Protected: $CI_COMMIT_REF_PROTECTED"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
```

This example prints only non-sensitive metadata. Never dump the entire environment to inspect a pipeline source because environment variables may contain secrets.

## 4. Designing Cache Keys Without Unintended Sharing

The cache key defines which storage region is restored and written. Keys that are too broad cause multiple branches or job types to share caches; keys that are too narrow reduce reuse and increase storage consumption.

A key should consider these elements:

- Dependency or tool category name, e.g. `npm`, `pip`, `maven`.
- Lockfile or dependency descriptor, so the cache rotates when dependencies change.
- Ref/branch if data must be isolated across branches at different trust levels.
- OS, architecture, or runtime if cached data is not cross-environment compatible.
- Trust level of producer/consumer if your GitLab setup and version require manual isolation.

Example npm cache keyed by lockfile and ref:

```yaml
cache:
  key:
    prefix: "npm-$CI_COMMIT_REF_SLUG"
    files:
      - package-lock.json
  paths:
    - .npm/
  policy: pull-push
```

`prefix` isolates caches by ref; `files` appends the lockfile checksum to the key. When the lockfile changes, a new key is generated and the old cache is no longer restored under that key. When protected/non-protected cache isolation is enabled, GitLab also applies the protection-status suffix.

### Do Not Use Fallback Keys to Bridge Two Trust Zones

`fallback_keys` lets the Runner try backup keys when the primary key is absent. While useful for reusing a dependency cache from an earlier run, overly broad fallback keys can inadvertently bridge branches or trust groups.

For instance, avoid a generic fallback like `npm-default` across both protected and untrusted pipelines unless cache isolation is verified:

```yaml
cache:
  key: "npm-$CI_COMMIT_REF_SLUG"
  fallback_keys:
    - npm-default
  paths:
    - .npm/
```

Design fallbacks strictly within the same trust domain. If a shared fallback is needed, verify whether your GitLab version applies protected/non-protected suffixes to fallback keys and ensure the source cache is only written by appropriate jobs. When uncertain, omit fallbacks rather than creating an uncontrolled sharing path.

### Avoid Generic Static Keys for Everything

Keys like `cache`, `dependencies`, or `build` can cause incompatible jobs to overwrite each other. Use prefixes describing the tool and runtime, adding lockfiles and refs as needed. Avoid mixing caches containing executable build outputs with dependency caches.

## 5. Controlling Read and Write Access with Cache Policy

`cache:policy` determines whether a job restores a cache, uploads a cache, or both:

| Policy | Behavior | Use Case |
| --- | --- | --- |
| `pull` | Only downloads the cache; does not upload a new cache | Test or consumer jobs that should not modify a shared cache |
| `push` | Only uploads the cache; does not restore prior cache | Jobs rebuilding a fresh cache on a dedicated workflow without needing old data |
| `pull-push` | Downloads input cache and uploads cache after the job | Trusted producer job managing cache within the same trust domain |

The default is typically `pull-push`. If every job uses `pull-push` on the same key, multiple jobs can upload concurrently and overwrite each other. For dependency data, typically designate one explicit producer job using `pull-push` and set other jobs to `pull`.

Example:

```yaml
stages:
  - prepare
  - test

prepare-dependencies:
  stage: prepare
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  cache:
    key:
      prefix: "npm-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm

test-app:
  stage: test
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  cache:
    key:
      prefix: "npm-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
  script:
    - npm ci --cache .npm
    - npm test
```

This example targets protected branches: the preparation job has permission to upload the cache, while the test job only reads it. `npm ci` still installs from the lockfile and cleans `node_modules`; the `.npm/` cache is merely downloaded package data, not a trusted build result. For non-protected or MR pipelines, apply separate rules aligned with your trust policy; never let untrusted jobs write to keys consumed by protected jobs.

### Disabling Cache for Untrusted Jobs

If a job handles code from forks or untrusted sources and does not require caching to meet runtime targets, you can disable cache for that job:

```yaml
untrusted-mr-check:
  cache: []
  script:
    - npm ci
    - npm test
```

This is a straightforward choice when isolation outweighs speed. If you want dedicated caching for untrusted branches/MRs, use an isolated key and treat contents in that region as untrusted. Never allow untrusted jobs to write to protected caches or caches shared with higher-privileged jobs.

## 6. Merge Requests, Forks, and Cache Poisoning

Merge request pipelines can execute new code before it is merged. With forks, contributors can control both source code and `.gitlab-ci.yml` inside the fork. Therefore, jobs from forks must not be permitted to write to caches used by the upstream project's pipelines or protected branches.

Principles to apply:

1. Keep protected and non-protected cache isolation enabled in GitLab settings.
2. Key caches by ref or trust domain to prevent unrelated branches from writing to the same area.
3. Never use shared fallback keys that could connect untrusted caches to release caches.
4. Restrict untrusted jobs to `pull` or disable cache; if permitted to write, restrict them to their own isolated region.
5. Never expose secrets to fork pipelines just because a job needs to install dependencies.
6. Separate runners with access to sensitive infrastructure from runners executing untrusted code.
7. Never trust binaries/scripts pulled from a cache without verifying source and integrity.

Not every merge request comes from a fork, and not every internal branch carries the same risk. Policies should reflect who can modify code, which ref runs the pipeline, which runner executes it, and which cache backend is shared.

## 7. Cache Backends and Sharing Scope

Runners can store caches locally on the host or use a distributed cache backend like object storage. Storage choice affects whether other jobs can restore the cache:

- Local caches depend on jobs running again on a runner with the same cache area and compatible configuration.
- Distributed caches allow multiple runners to access the same cache objects via the configured backend.
- Shared runners or runners sharing a backend can widen the set of projects/jobs interacting with caches if keys and permissions are misconfigured.

A cache key is a logical object identifier, not an access control mechanism. Who can read/write the backend also depends on Runner configuration, project settings, credentials, and object storage infrastructure. Never share backend credentials with job scripts; only the Runner should hold cache storage credentials per operational design.

For sensitive workloads or pipelines with varying trust levels, consider dedicated backends/runners or distinct cache policies. Inspect `config.toml`, cache adapters, and bucket permissions without printing access keys or secrets to logs.

## 8. Clearing Caches and Investigating Suspected Poisoning

When a cache is corrupted, holds stale data, or is suspected of poisoning, you may need to invalidate the current cache and rotate to a new key. In GitLab, a project's **Clear runner caches** action typically creates a new cache index so subsequent runs use updated keys. Old cache objects may remain in the backend until storage lifecycle/retention deletes them.

Response procedure:

1. Identify affected projects, refs, jobs, and cache keys.
2. Temporarily block untrusted jobs from continuing to upload to the investigated cache region.
3. Clear the cache or rotate keys in a controlled manner so new jobs stop restoring suspicious objects.
4. Inspect producer logs, upload timestamps, runners, and pipelines that wrote the cache.
5. Delete old objects in the backend per administrative procedures if needed; do not change the key and assume old data was physically wiped.
6. Re-run dependency installation from lockfiles and trusted package sources.
7. Verify builds/tests and monitor whether the new cache receives any anomalous writes.

Cache poisoning can alter dependencies or executed tools. If there is evidence malicious content ran inside a job, treat it as a security incident: assess any secrets the job could access, affected runners/hosts, and artifacts/images built during that window.

## 9. Diagnosing Cache Errors and Unintended Sharing

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| Protected branch fails to restore created cache | Cache isolation added a suffix; different key, lockfile, or index | Inspect effective key, protected status, and most recent cache clear |
| Non-protected job restores unexpected cache | Cache isolation disabled or overly broad key/fallback | Check project settings, fallback keys, and prefixes |
| Cache miss after updating lockfile | Key uses lockfile checksum and therefore changed | Expected behavior; job builds new cache for current lockfile |
| Cache changes unexpectedly between runs | Multiple jobs uploading via `pull-push` or untrusted pipeline writing same key | Check producer, policy, ref, and upload timestamps |
| Cache does not appear on another runner | Using local cache or distributed backend not working | Inspect executor, runner config, cache adapter, and object storage |
| Test job receives unfamiliar packages or binaries | Cache holds executable data or unverified dependencies | Clear/rotate key, reinstall from lockfile, and verify package sources |
| Cache cleared yet old objects remain | Clearing bumps key/index; backend retention has not purged old objects | Check lifecycle policies and object storage cleanup procedures |

When debugging, you can print non-sensitive keys for comparison:

```yaml
inspect-cache-context:
  script:
    - echo "Ref: $CI_COMMIT_REF_NAME"
    - echo "Protected ref: $CI_COMMIT_REF_PROTECTED"
    - echo "Pipeline source: $CI_PIPELINE_SOURCE"
    - echo "Cache prefix: npm-$CI_COMMIT_REF_SLUG"
```

GitLab/Runner may append suffixes or indices to the effective key. Runner logs generally show the cache key and restore/upload operations. Never print backend credentials, tokens, or sensitive cache contents during investigation.

## 10. Cache Policy Patterns by Trust Domain

A practical policy can be divided into three groups:

| Job Group | Cache | Write Permission | Reason |
| --- | --- | --- | --- |
| Jobs on protected branches/tags | Protected cache, keyed by lockfile and ref/toolchain | One designated producer using `pull-push`; others `pull` | Reuse within trusted boundary and limit overwrites |
| Jobs on unprotected internal branches | Dedicated non-protected cache per ref | Producers on the same ref may write if trust level is acceptable | Never shared with release caches |
| Jobs from forks or untrusted code | No cache or isolated cache with separate key | Best not to write shared caches; if writing, strictly isolated to own region | Reduces risk of cache poisoning into trusted pipelines |

Example configuration splitting jobs by protected status:

```yaml
trusted-check:
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED == "true"'
  cache:
    key:
      prefix: "npm-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
  script:
    - npm ci --cache .npm
    - npm test

untrusted-check:
  rules:
    - if: '$CI_COMMIT_REF_PROTECTED != "true"'
  cache: []
  script:
    - npm ci
    - npm test
```

This illustrates a simple policy: jobs on protected refs use ref- and lockfile-keyed caches; unprotected jobs disable caching. In real pipelines, you may need extra conditions for pipeline source, tags, merge requests, or runner types. Verify variable values across each pipeline type before applying rules, while maintaining project-level protected branch controls and runner permissions.

## 11. Checklist Before Enabling Pipeline Caching

- Identify which data is regenerable and genuinely reduces execution time.
- Never cache secrets, credential files, home directories, or the entire workspace.
- Verify protected/non-protected cache isolation is enabled and works as expected on your GitLab/Runner version.
- Design keys with clear prefixes, lockfiles, and refs/trust domains where needed.
- Audit all `fallback_keys`; ensure fallbacks never bridge protected and untrusted contexts.
- Pick `pull`, `push`, or `pull-push` based on producer/consumer roles.
- Restrict untrusted jobs from writing caches consumed by higher-privileged jobs.
- Verify runner/cache backend does not share caches beyond the intended scope.
- Establish a process for clearing/rotating keys and investigating cache poisoning.
- Use artifacts or registries for outputs requiring correctness and commit-level traceability.

Separating caches by trust level lets pipelines leverage downloaded data without letting untrusted code affect release jobs. When keys, fallbacks, policies, and backends are clearly designed, cache acts as a controlled performance optimization rather than an unintended data channel across pipelines.
