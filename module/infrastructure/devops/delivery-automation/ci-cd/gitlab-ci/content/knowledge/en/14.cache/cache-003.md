# Cache Keys by Branch, Lockfile, Platform, and Tool Version

Cache helps GitLab CI/CD reuse data across jobs and pipelines, typically downloaded dependencies or regenerable intermediate data. However, a cache is only reused when a job finds the right cache key. If the key is too broad, different branches or environments can overwrite each other's caches. If the key is too specific, the pipeline creates many small caches that are rarely reused.

A good cache key should reflect the factors that affect compatibility of the stored data. For dependencies, common factors include branch, lockfile, operating system, CPU architecture, and runtime or package manager version. This lesson shows how to combine these factors using **cache:key**, **cache:key:files**, and **cache:key:prefix**.

## 1. Cache Keys Determine Which Data Is Reused

GitLab uses a cache key to identify a cache package. Jobs using the same key look up and can reuse the same cache, even across different pipelines. If no key is declared, GitLab uses the default key **default**; any job without a specified key can share that same cache.

Example:

~~~yaml
install_dependencies:
  stage: prepare
  image: node:22-bookworm
  script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key: node-dependencies
    paths:
      - .npm/
~~~

The job above saves npm's cache directory under the key **node-dependencies**. Jobs using the same key and cache path can restore this data. If the project changes its lockfile, moves to another platform, or upgrades tool versions, the static key stays unchanged. That can cause an old cache to be used in an incompatible environment.

Cache is a performance optimization, not a mandatory data source. A runner may miss the cache because it runs on another host, the cache was deleted, or the cache backend is temporarily unavailable. Dependency installation commands must still succeed when the cache is empty.

## 2. Branch-Based Key Strategies

The **CI_COMMIT_REF_SLUG** variable provides a normalized branch or tag name suitable for cache keys. It replaces invalid characters with hyphens and eliminates slashes commonly found in branch names like **feature/login**.

~~~yaml
cache:
  key: "node-$CI_COMMIT_REF_SLUG"
  paths:
    - .npm/
~~~

With this configuration, the **main** and **feature/login** branches have distinct keys. Each branch can build and update its own cache. Cache keys cannot contain slashes or consist solely of dots; using **CI_COMMIT_REF_SLUG** avoids the problem of branch names containing slashes.

| Strategy | Advantages | Limitations |
|---|---|---|
| Per-branch key | Isolates caches across branches; less mutual overwriting. | Each branch may need to download dependencies on its first run even if the lockfile is identical. |
| Shared key across branches | Better cache reuse when dependencies match. | Multiple pipelines may write to the cache concurrently; requires ensuring data compatibility and avoiding unintended overwrites. |

A slug may truncate or normalize branch names, so two distinct names can occasionally produce the same slug. If strict isolation is needed for a specific group of branches, consider adding a dedicated prefix convention or separate cache for that group.

## 3. Generating Keys from Lockfile Contents Using files

For dependencies, a lockfile is usually a better signal than a branch name. When lockfile contents change, the set of dependency versions may change; when contents are unchanged, the dependency cache can generally be reused across commits.

GitLab supports **cache:key:files** to generate a key from the content checksum of the specified files:

~~~yaml
cache:
  key:
    files:
      - package-lock.json
  paths:
    - .npm/
~~~

GitLab computes a checksum from the contents of **package-lock.json**. While the lockfile remains unchanged, branches and pipelines receive the same key. When the lockfile changes, a new key is generated and the old cache is not mistakenly reused for the new dependency set.

Points to keep in mind:

- File paths are relative to the project directory.
- Glob patterns starting with double asterisks can be used if the repository has a multi-package layout to locate lockfiles in subdirectories.
- CI/CD variables are not supported inside the **files** list.
- Non-existent files are ignored when computing the key. If none of the listed files exist, GitLab falls back to the **default** key.
- Under standard stable configuration, up to two files can be declared. GitLab documentation notes this limit can increase to ten files starting in GitLab 19.5 when the corresponding feature flag is enabled; do not assume that feature is enabled on your instance.

For Node.js projects, use **package-lock.json**, **yarn.lock**, or **pnpm-lock.yaml** matching your package manager. For other ecosystems, pick the equivalent dependency lockfile such as **Gemfile.lock**, **poetry.lock**, **uv.lock**, **composer.lock**, **Cargo.lock**, or **go.sum**.

Do not rely solely on **package.json** as the cache signal if the project already has a lockfile. Manifest files often specify version ranges, whereas a lockfile describes the exact versions an installation needs to reproduce.

## 4. Combining prefix with Lockfiles

A lockfile-based key can be shared across branches. However, dependencies may include binaries or data tied to a platform and tool version. GitLab lets you combine **prefix** with the checksum of **files** to add further dimensions of separation.

The example below separates caches by branch, Linux AMD64 platform, and Node.js/npm version group; the lockfile checksum is appended to the key:

~~~yaml
install_dependencies:
  stage: prepare
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - node --version
    - npm --version
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push
~~~

The combined key consists of four components:

1. **linux-amd64** identifies the platform the job is configured to run on. The **linux-amd64** tag here is assigned to the Runner by the organization; it must actually point to Runners executing on that platform.
2. **node22-npm10** describes the tool version group. This example assumes the image uses Node.js 22 and npm 10; verify with **node --version** and **npm --version**, then update the prefix when upgrading versions.
3. **CI_COMMIT_REF_SLUG** isolates the cache by branch or tag.
4. GitLab appends the content checksum of **package-lock.json** to produce the final key.

**prefix** accepts strings and CI/CD variables; **files** accepts file paths and does not interpolate variables. Do not put **$CI_COMMIT_REF_SLUG** inside the **files** list because GitLab does not support variables there.

If you want branches to share a cache when they share the same lockfile and toolchain, remove the branch segment from the prefix:

~~~yaml
cache:
  key:
    prefix: "linux-amd64-node22-npm10"
    files:
      - package-lock.json
  paths:
    - .npm/
~~~

Now two branches with the same lockfile, platform, and tool versions will look up the same cache. Choose this approach when cached data is compatible across branches and the team accepts multiple pipelines updating the cache.

## 5. Separating by Operating System, Architecture, and Toolchain

Not every cache can be shared across all environments. A directory of downloaded packages is generally more portable than a directory of compiled binaries. If a cache contains binaries, native modules, or build artifacts, consider:

- Operating system: Linux, Windows, or macOS.
- Architecture: x86_64/AMD64, ARM64, or other platforms.
- Runtime version: Node.js, Python, Ruby, Java, or Go.
- Package manager and build tool versions: npm, pnpm, Yarn, pip, Poetry, Maven, Gradle, compiler, or linker.
- ABI and system libraries that binaries depend on.

Example prefixes for different environments:

| Environment | Suggested Prefix |
|---|---|
| Linux AMD64, Node.js 22, npm 10 | **linux-amd64-node22-npm10** |
| Linux ARM64, Node.js 22, npm 10 | **linux-arm64-node22-npm10** |
| Windows AMD64, Node.js 22, npm 10 | **windows-amd64-node22-npm10** |
| Linux AMD64, Node.js 20, npm 10 | **linux-amd64-node20-npm10** |

Do not infer the job's architecture solely from the image name. A multi-architecture image can run on different platforms depending on the Runner. Assign Runner tags or configure jobs explicitly so the prefix accurately reflects the actual environment. The **CI_RUNNER_EXECUTABLE_ARCH** variable describes the architecture of the Runner binary; it does not necessarily match the architecture of the job's container or build environment.

If you change compiler, runtime, or package manager versions and the cache holds version-dependent data, update the toolchain segment in the prefix. When a cache stores only portable downloaded packages, a less granular key can suffice; when it contains native modules or binaries, stricter separation is required.

## 6. How Do files and files_commits Differ?

Alongside **cache:key:files**, GitLab offers **cache:key:files_commits**. Both mechanisms derive a key from files, but based on different signals:

| Mechanism | When Does the Key Change? | Appropriate Use Case |
|---|---|---|
| **files** | File contents change. | Lockfile-based dependency caches; identical contents can share caches across commits or branches. |
| **files_commits** | The latest commit affecting the files changes. | When you want a new cache whenever a file is recommitted, even if the final content is identical. |

Example using **files_commits**:

~~~yaml
cache:
  key:
    files_commits:
      - package.json
      - package-lock.json
  paths:
    - .npm/
~~~

The key changes whenever the latest commit modifying any listed file changes. If a file is edited and later reverted to its previous content, the key can still differ because the most recent commit changed.

Do not use **files** and **files_commits** together in the same cache key configuration. For dependencies, **files** is usually the more predictable option because lockfile contents determine the set of versions to install.

## 7. Organizing Cache-Writing and Cache-Reading Jobs

An identical cache key does not mean every job should write to the cache concurrently. Two jobs downloading, modifying, and uploading the same cache can overwrite each other's updates. The **policy** attribute controls how a job interacts with the cache:

| Policy | Behavior |
|---|---|
| **pull-push** | Downloads the cache if available, then uploads the updated cache. This is the default. |
| **pull** | Only downloads the cache; does not upload back. Suitable for cache-consuming jobs. |
| **push** | Only uploads the cache; does not download beforehand. Suitable for jobs dedicated to building the cache. |

Example with one cache-preparation job and two read-only test jobs:

~~~yaml
stages:
  - prepare
  - test

prepare_npm_cache:
  stage: prepare
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - npm ci --cache .npm --prefer-offline
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull-push

unit_tests:
  stage: test
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run test:unit
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull

integration_tests:
  stage: test
  image: node:22-bookworm
  tags:
    - linux-amd64
  script:
    - npm ci --cache .npm --prefer-offline
    - npm run test:integration
  cache:
    key:
      prefix: "linux-amd64-node22-npm10-$CI_COMMIT_REF_SLUG"
      files:
        - package-lock.json
    paths:
      - .npm/
    policy: pull
~~~

The **prepare_npm_cache** job can pull an existing cache, install dependencies, and upload the updated cache. The test jobs only pull the cache, preventing simultaneous overwrites of a shared cache. Every job still runs **npm ci** because the **.npm/** cache holds downloaded packages to speed up installation, not a pre-guaranteed **node_modules/** directory.

In real pipelines, the first job can use **pull-push** and parallel jobs can use **pull**. If pipelines run from multiple branches or concurrently, carefully plan key naming and cache-producing jobs to avoid unintended overwrites.

## 8. Protecting Caches of Protected and Unprotected Branches

GitLab separates caches for protected refs and non-protected refs by default to reduce the risk of an untrusted pipeline writing data into a cache consumed by trusted release pipelines.

GitLab automatically appends a suffix such as **-protected** or **-non_protected** to the cache key depending on the version's policy and pipeline context. In newer versions, both the ref's protected status and the triggering user's permissions may influence the suffix. Consequently, the effective cache key may differ from the literal prefix string written in YAML.

You can adjust this behavior via **Use separate caches for protected branches** under Settings > CI/CD or via the **cache:unprotect** attribute. When sharing is enabled, users without access to protected branches can read or write to the cache key used by protected branches. Only disable this isolation when all users with Developer permissions are trusted to produce cached data.

Never use a shared cache to pass secrets, tokens, or configuration files containing credentials. Caches can be restored by other jobs with the same key and access scope; cached content must be treated as data readable or writable by other jobs.

## 9. A Cache Key Does Not Guarantee Cache Availability

Cache is a performance optimization and depends on Runner configuration:

- If jobs run on the same Runner, local cache can usually be reused.
- If jobs run across different Runners, a distributed cache or properly configured shared directory is required to share caches.
- Two Runners with different architectures or environments may not be able to share a cache containing binaries.
- Caches may be deleted, run out of storage, fail to upload, or be overwritten by another job.
- GitLab limits the number of separate caches in a single job; current configurations support up to four caches.

Therefore, scripts must be able to regenerate data on a cache miss. For mandatory outputs such as build packages passed to a deploy job, use **artifacts** or a package registry. Cache does not replace artifacts and should never be the sole channel for delivering critical outputs.

## 10. Common Errors

| Symptom | Cause | Resolution |
|---|---|---|
| Cache is not reused after changing the lockfile | The lockfile-based key changed, so GitLab created a new cache. | This is expected behavior; let the job create a fresh cache from current dependencies. |
| Two branches do not share a cache despite identical lockfiles | The prefix includes **CI_COMMIT_REF_SLUG**. | Remove the branch segment from the prefix if you want to share caches across branches. |
| Two platforms pick up the wrong cache | Key lacks OS or architecture. | Add platform to the prefix and assign matching Runner tags. |
| Upgraded Node.js but old cache is still restored | Tool version was not updated in the prefix. | Update the tool version segment or pin the image explicitly. |
| Cache keeps getting overwritten across jobs | Multiple jobs share a key but have different cache paths or contents. | Split keys by purpose or use one writer job and `pull` for the others. |
| Cache is missing on another Runner | Cache is stored locally only or Runner lacks distributed cache config. | Enable distributed cache or provide Runners with shared storage. |
| Unprotected branch reads release cache | Protected cache isolation was disabled or **cache:unprotect: true** is set. | Re-enable cache isolation and audit Runner and pipeline permissions. |
| Key always falls back to default | None of the files in **cache:key:files** exist at the declared path. | Check the working directory, filenames, and lockfile locations. |
| Cache holds old packages and install is inaccurate | Treating cache as pre-installed dependencies instead of a package download cache. | Re-run the lockfile-enforcing install command, e.g. **npm ci**. |

When debugging, record the cache key displayed in GitLab job logs, the declared prefix, lockfiles, and job platform. Also check any protected/non-protected suffixes appended by GitLab and verify whether Runners share the same cache backend.

## 11. Hands-On Lab

In a test Node.js repository:

1. Create a static cache key and run pipelines on two branches to observe them sharing the cache.
2. Change the key to **node-$CI_COMMIT_REF_SLUG** and re-run to observe branch-isolated caching.
3. Switch to **cache:key:files** based on **package-lock.json**; run two branches with the same lockfile and compare keys.
4. Add a prefix containing platform, Node.js version, and npm version; verify tool version logs match the prefix.
5. Change a dependency so the lockfile updates, then confirm GitLab generates a new cache key.
6. Create a cache-preparation job using **pull-push** and test jobs using **pull**; inspect restore and upload logs.
7. Run a pipeline on a protected branch and another on an unprotected branch; observe the cache key suffix in logs.
8. Disable or clear the cache in the test environment and verify the pipeline still installs dependencies and passes tests without a cache.

## 12. Self-Check

- [ ] I can explain how a cache key identifies cached data across jobs and pipelines.
- [ ] I know how to use **CI_COMMIT_REF_SLUG** to create branch-scoped cache keys.
- [ ] I know how to use **cache:key:files** to change keys based on lockfile content.
- [ ] I can distinguish **files** from **files_commits**.
- [ ] I know how to use **prefix** to include branch, operating system, architecture, and tool version.
- [ ] I understand that CI/CD variables are not interpolated inside the **files** list.
- [ ] I know when to isolate caches by branch and when to share across branches.
- [ ] I can distinguish **pull-push**, **pull**, and **push**.
- [ ] I understand protected/non-protected cache isolation and the risks of sharing across them.
- [ ] I know caches can miss and pipelines must still regenerate dependencies when needed.

## References

- [GitLab Docs: Caching in GitLab CI/CD](https://docs.gitlab.com/ci/caching/)
- [GitLab Docs: cache:key, files, files_commits, and prefix](https://docs.gitlab.com/ci/yaml/#cachekey)
- [GitLab Docs: cache:policy and cache:unprotect](https://docs.gitlab.com/ci/yaml/#cachepolicy)
