# Reducing Checkout Time with the Right Git Strategy

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Before a job's script starts, GitLab Runner must prepare the working directory and fetch the source code at the pipeline's exact commit. For large repositories, repositories with many submodules, or repositories with heavy Git LFS files, this step can consume a substantial portion of pipeline duration.

Reducing checkout time is not just about fetching fewer commits. You need to pick a clone/fetch strategy suited to the runner type, fetch only the required history, avoid pulling unused submodules or LFS objects, and consider sparse checkout or partial clones for monorepos. This lesson guides you through measuring source retrieval time and choosing the right configuration for each job.

After this lesson, learners will be able to:

- Identify the components that make up checkout time.
- Distinguish `GIT_STRATEGY` values: `clone`, `fetch`, `none`, and `empty`.
- Choose `GIT_DEPTH` according to the needs of build, test, merge request, and release jobs.
- Avoid shallow clone failures when Git history, tags, or merge bases are required.
- Reduce the overhead of fetching submodules and Git LFS objects.
- Distinguish sparse checkout from partial clone.
- Use GitLab Runner variables such as `GIT_SUBMODULE_DEPTH`, `GIT_LFS_PULL_FLAGS`, and `GIT_CLONE_EXTRA_FLAGS` under the right conditions.
- Maintain workspace isolation, cleanliness, and reproducibility while optimizing.

## 1. What Makes Up Checkout Time?

In job logs, source retrieval typically appears under `Getting source from Git repository`. Actual time can span several stages:

1. Preparing the build directory and worktree.
2. Cloning the repository or reusing an existing worktree.
3. Fetching commits, refs, and Git objects from the remote.
4. Checking out the pipeline commit into the working tree.
5. Cleaning leftover files from previous jobs.
6. Initializing and updating submodules.
7. Downloading Git LFS objects.
8. Unpacking objects and writing thousands or millions of files to the filesystem.

Each stage has a different bottleneck. Repositories with long histories can spend bandwidth downloading packfiles; monorepos with many small files can slow down on filesystem operations; submodules can open many network connections; LFS can download large media files. Changing `GIT_DEPTH` alone will not solve every case.

## 2. Measure Before Optimizing

First, establish a baseline across multiple pipelines of the same type. Record job start time, duration of the `Getting source from Git repository` section, cache/artifact restore time, and script duration. Compare runs on the same runner type and for the same commit or roughly equivalent repository size.

Inside a job, you can log diagnostic information:

```yaml
checkout_diagnostics:
  stage: test
  script:
    - echo "strategy=$GIT_STRATEGY depth=$GIT_DEPTH"
    - git rev-parse --short HEAD
    - git rev-parse --is-shallow-repository
    - git count-objects -vH
    - du -sh .git . 2>/dev/null || true
```

These commands run after the Runner has checked out the code, so they inspect repository state rather than directly timing checkout. To measure checkout separately, read timestamps from the job log and compare across runs.

Distinguish between:

- **Runner queue time:** the job waiting for a runner to pick it up.
- **Source preparation time:** Git fetch/clone/checkout, submodules, and LFS.
- **Cache/artifact time:** downloading dependency caches or artifacts.
- **Build time:** compiling, testing, and packaging.

If most of the time is spent on caching or building, changing the Git strategy will not bring noticeable gains. If checkout time fluctuates widely between runs, check whether runners retain worktrees and whether concurrent load is too high.

## 3. Choosing `GIT_STRATEGY`: `clone`, `fetch`, `none`, or `empty`

`GIT_STRATEGY` determines how the Runner prepares the build directory and obtains source code. It can be set in project Settings > CI/CD or overridden at the pipeline/job level via variables.

| Value | How it works | When appropriate | Trade-offs |
| --- | --- | --- | --- |
| `clone` | Deletes any existing worktree and performs a fresh repository clone per job. | Runners do not persist workspaces; jobs need a clean, isolated environment. | Usually takes the most time and bandwidth. |
| `fetch` | Reuses an existing worktree if present, cleans old changes, and fetches the new commit; clones if no worktree exists. | Runners can retain workspaces across jobs, such as certain Shell or Docker executor setups. | Faster when reused; depends on prior worktrees and runner configuration. |
| `none` | Reuses the build directory while skipping normal Git operations. | Job processes only provided artifacts/caches and manages its inputs directly. | Source code may be stale; old caches/artifacts may remain. |
| `empty` | Deletes and recreates a fresh build directory, then downloads caches/artifacts; skips fetching Git source. | Job does not need the repository and wants a clean workspace. | No source code; artifacts/caches must supply all required data. |

Example using `fetch` for standard jobs:

```yaml
variables:
  GIT_STRATEGY: fetch
  GIT_DEPTH: "1"

stages:
  - test

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh
```

`fetch` helps only when runners actually persist worktrees across jobs. With ephemeral runner environments, no worktree exists and the Runner ends up cloning again anyway. In that case, `clone` is more predictable; focus on reducing depth, submodules, and LFS instead.

### 3.1. When to Use `none` or `empty`?

Example of a job that only deploys an artifact built in an earlier job:

```yaml
deploy_from_artifact:
  stage: deploy
  variables:
    GIT_STRATEGY: empty
  needs:
    - job: package_app
      artifacts: true
  script:
    - ./deploy/deploy.sh dist/app.tar.gz
```

`empty` creates a fresh workspace and then downloads artifacts. This is usually safer than `none` when a job does not need source code. `none` can retain files from an old workspace and skips `pre_get_sources_script`/`post_get_sources_script` hooks; if used, read only data explicitly provided via artifacts or cache.

Do not use `none` just to save a few seconds when a job actually needs current source code. It can silently run against stale code without clear errors.

## 4. Using `GIT_DEPTH` to Limit History

Shallow cloning fetches only part of the Git history. GitLab Runner controls depth via `GIT_DEPTH`; the value is passed to `git clone` or `git fetch`.

```yaml
variables:
  GIT_DEPTH: "1"
```

For build, lint, unit test, or scan jobs that only need the contents of the pipeline commit, depth `1` is typically fast. Newly created projects on GitLab default to a depth of `20` unless changed in project settings. Set `GIT_DEPTH: "0"` to fetch full history and refs per fetch configuration.

| Depth | Meaning | When to use |
| --- | --- | --- |
| `1` | Fetches only the pipeline commit and minimal data needed to check it out. | Builds/tests/lints that do not read history. |
| `10`, `20`, `50` | Fetches additional history behind the pipeline commit. | Jobs that need some recent history. |
| `0` | Disables shallow clone and fetches all needed history. | Release notes, `git describe`, `git log`, `git merge-base`, or tasks needing full tags/history. |

Note that depth counts graph steps from the pipeline commit, not always linear commits. Git follows every parent of a merge commit; therefore, depth `20` in a repository with merge commits may download more than 20 commits. With a linear fast-forward history, commit counts align more closely with depth.

## 5. Shallow Clones and Commands Requiring Git History

Some commands can fail or return incomplete results on a shallow repository:

- `git log` shows commits only up to the fetched history boundary.
- `git describe --tags` may fail to find the nearest tag.
- `git merge-base` may fail to find a common ancestor if needed history has not been fetched.
- Tools generating changelogs or computing versions from Git history may produce incorrect results.
- Some change-analysis tools need the merge request's base commit.

Do not set `GIT_DEPTH: "0"` globally just because one job needs history. Increase depth or disable shallow cloning specifically for that job:

```yaml
release_notes:
  stage: release
  variables:
    GIT_DEPTH: "0"
  script:
    - git describe --tags --always
    - git log -20 --oneline
    - ./ci/generate-release-notes.sh
```

Remaining build/test jobs can keep depth `1`. This reduces data transfer for most of the pipeline without breaking the release step.

### 5.1. Fetching Only the Needed Base Commit for Merge Requests

If a job only needs to diff changed files in an MR, it does not necessarily need the entire history. You can fetch just the base commit with a small depth:

```yaml
list_changed_files:
  stage: test
  variables:
    GIT_DEPTH: "1"
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - BASE_SHA="${CI_MERGE_REQUEST_TARGET_BRANCH_SHA:-$CI_MERGE_REQUEST_DIFF_BASE_SHA}"
    - git fetch --depth=1 origin "$BASE_SHA"
    - git diff --name-only "$BASE_SHA" HEAD
```

In merged results pipelines, `CI_MERGE_REQUEST_TARGET_BRANCH_SHA` is the target branch commit used as the base for the merge result. In regular MR pipelines, this variable is empty; you can fall back to `CI_MERGE_REQUEST_DIFF_BASE_SHA`. `git diff` compares two commits directly, so it does not need the entire history between them.

After a shallow clone, if you manually call `git fetch`, specify `--depth` or `--deepen` when appropriate. An unbounded fetch can download far more history than expected when two commits share no common history inside a shallow repository.

## 6. Optimizing Submodules

A submodule is a separate repository mounted at a path inside the main repository. If a project has many or large submodules, each checkout can open additional network connections and download many objects.

GitLab Runner supports:

| Variable | Effect |
| --- | --- |
| `GIT_SUBMODULE_STRATEGY` | `none` skips submodules (default); `normal` fetches top-level submodules; `recursive` fetches nested submodules too. |
| `GIT_SUBMODULE_DEPTH` | Limits submodule history independently of `GIT_DEPTH`. |
| `GIT_SUBMODULE_PATHS` | Specifies submodules to sync or exclude. |
| `GIT_SUBMODULE_UPDATE_FLAGS` | Passes extra flags to `git submodule update`, such as `--jobs 4`. |
| `GIT_SUBMODULE_FORCE_HTTPS` | Converts Git/SSH submodule URLs on the same GitLab instance to HTTPS when needed. |

Example fetching only two submodules needed by a job with limited history:

```yaml
build_service:
  stage: build
  variables:
    GIT_SUBMODULE_STRATEGY: normal
    GIT_SUBMODULE_PATHS: "libs/common libs/contracts"
    GIT_SUBMODULE_DEPTH: "1"
    GIT_SUBMODULE_UPDATE_FLAGS: "--jobs 4"
  script:
    - ./ci/build-service.sh
```

If a build needs nested submodules, use `recursive`. If a job does not use submodules, keep `none` to avoid unnecessary fetches.

Do not use `--remote` merely for speed. That flag fetches the latest revision from the remote instead of the submodule commit pinned in the superproject, making builds non-reproducible and potentially causing two pipeline runs of the same commit to use different dependencies. Keep submodules at the commit recorded in the main repository and update them intentionally.

For private submodules, check `CI_JOB_TOKEN` permissions and the submodule repository's allowlist configuration. Authentication errors are often mistaken for checkout or network failures.

## 7. Optimizing Git LFS

Git LFS stores large file contents outside the Git object database and leaves pointer files in the repository. If every job downloads all LFS objects, checkout can consume considerable time and disk even when a job only needs a subset of data.

If the Runner supports `GIT_LFS_PULL_FLAGS` (introduced in GitLab Runner 19.6), you can download only needed paths:

```yaml
build_assets:
  stage: build
  variables:
    GIT_LFS_PULL_FLAGS: "--include=assets/**,models/** --exclude=videos/**"
  script:
    - ./ci/build-assets.sh
```

The Runner invokes `git lfs pull` with these flags. Patterns are separated according to Git LFS syntax; the variable value is split on whitespace by the Runner, so avoid patterns containing spaces and do not wrap patterns in quotes.

For Runners that do not yet support this variable, skip automatic downloads with `GIT_LFS_SKIP_SMUDGE: "true"`, then invoke `git lfs pull` selectively in your script:

```yaml
build_assets:
  stage: build
  variables:
    GIT_LFS_SKIP_SMUDGE: "true"
  script:
    - git lfs pull --include="assets/**,models/**" --exclude="videos/**"
    - ./ci/build-assets.sh
```

When LFS objects are skipped, files in the working tree are just small pointers. Any job needing actual file contents must pull objects before using them. For instance, a security scanner or test reading LFS files without pulling objects would inspect pointers instead of the intended content.

## 8. Sparse Checkout and Partial Clone for Monorepos

In a monorepo, a job might only need `apps/api/` and `libs/common/` while the repository holds many other applications, docs, and assets. Two techniques can cut costs:

- **Sparse checkout:** restricts which paths are materialized into the working tree. It reduces the number of files checked out and filesystem operations.
- **Partial clone:** restricts which Git objects are downloaded from the server. For example, `--filter=blob:none` skips file contents (blobs) until Git needs them.

These two techniques complement each other. Sparse checkout alone may still download many Git objects; partial clone combined with sparse checkout reduces both transferred data and materialized files. When a job accesses an unfetched file, Git may fetch that blob on demand from the remote.

Git supports:

```bash
git clone --filter=blob:none --sparse https://git.example.com/group/monorepo.git
cd monorepo
git sparse-checkout set apps/api libs/common
```

In GitLab Runner, you can configure native cloning with `GIT_CLONE_EXTRA_FLAGS` if the runner/helper and Git versions meet requirements. Example:

```yaml
build_api:
  stage: build
  variables:
    FF_USE_GIT_NATIVE_CLONE: "true"
    GIT_STRATEGY: clone
    GIT_CLONE_EXTRA_FLAGS: "--filter=blob:none --sparse"
  script:
    - git sparse-checkout set apps/api libs/common
    - ./ci/build-api.sh
```

`GIT_CLONE_EXTRA_FLAGS` works only with native Git clone, `GIT_STRATEGY: clone`, and a sufficiently recent Git client (Runner documentation currently requires Git 2.49 or later; Linux helper image 18.1+ satisfies this). Partial clone also depends on server support for filters. Test on your specific runner and verify whether blobs are downloaded on demand.

If a job ends up needing nearly the whole repository, sparse/partial clone may not help and can generate extra blob-fetch requests. Use this technique when a job genuinely needs only a small slice of a monorepo with clearly defined dependency paths.

## 9. Controlling Fetch/Clone Flags

GitLab Runner provides two variables for extra flags:

- `GIT_FETCH_EXTRA_FLAGS`: appends options to `git fetch`. The Runner still retains default parameters such as depth, refspec, and remote `origin`; defaults typically include `--prune --quiet`.
- `GIT_CLONE_EXTRA_FLAGS`: appends options to native `git clone`, such as `--reference-if-available` or partial clone flags. Requires enabling native clone and using `GIT_STRATEGY: clone`.

Example enabling more readable output when investigating fetch behavior:

```yaml
diagnose_checkout:
  variables:
    GIT_STRATEGY: fetch
    GIT_FETCH_EXTRA_FLAGS: "--prune"
  script:
    - git status --short --branch
```

Do not use `GIT_FETCH_EXTRA_FLAGS` to replace `GIT_DEPTH`; history depth should be set with its dedicated variable. Also avoid adding custom refspecs unless you understand which branches, tags, or commits a job requires; missing refs can break `git describe`, release jobs, or MR analysis.

## 10. Worktree Reuse and Runner Configuration

`fetch` is faster only if jobs can access a worktree from a prior run. Runners can retain worktrees in certain Shell/Docker executor setups, depending on `builds_dir`, concurrency, and environment lifecycle.

If using `GIT_CLONE_PATH`, the path must be inside `$CI_BUILDS_DIR` and the runner must have `custom_build_dir` enabled. When a runner has concurrency greater than 1, each job needs a distinct path so concurrent jobs do not modify the same worktree.

Example:

```yaml
variables:
  GIT_CLONE_PATH: "$CI_BUILDS_DIR/$CI_CONCURRENT_ID/$CI_PROJECT_PATH"
  GIT_STRATEGY: fetch
  GIT_DEPTH: "1"
```

`CI_CONCURRENT_ID` gives each concurrent execution slot its own path, while allowing that slot to be reused on future runs. Check your runner config to make sure paths remain stable within the reuse scope and are never shared by two jobs at the same time.

## 11. Keeping the Workspace Clean When Using `fetch`

With `fetch`, the Runner runs `git clean` to remove leftover changes in the worktree. By default, `GIT_CLEAN_FLAGS` is `-ffdx`, covering untracked and ignored files. This is an important safeguard against a job reading files left behind by a previous job.

It can be adjusted via `GIT_CLEAN_FLAGS`, though setting `none` skips the clean step:

```yaml
variables:
  GIT_CLEAN_FLAGS: none
```

Do not use this as a default optimization. Stale build files, configuration files, or sensitive data can remain in the workspace and affect results. To preserve dependency caches, use GitLab's `cache` mechanism with proper directories and keys rather than relying on leftover files in the worktree.

`GIT_CHECKOUT: "false"` also stops the Runner from checking out the pipeline commit; with `fetch`, the worktree can stay on whatever revision it already holds, and `git clean` is disabled. Use this only when the job explicitly manages fetch/checkout itself—not as a general checkout shortcut for all jobs.

## 12. Dependency Cache Is Not a Git Checkout Cache

GitLab cache is typically used to hold downloaded dependencies like `.m2/repository`, `.npm/`, or `.gradle/caches`. It does not replace `GIT_STRATEGY` and does not automatically speed up fetching Git history.

Maven cache example:

```yaml
variables:
  MAVEN_OPTS: "-Dmaven.repo.local=$CI_PROJECT_DIR/.m2/repository"

cache:
  key:
    files:
      - pom.xml
  paths:
    - .m2/repository/

test:
  script:
    - ./mvnw --batch-mode test
```

Cache cuts dependency downloads after source preparation. Do not cache `.git` under a shared key across branches/projects without strict ref and access controls; reusing Git objects or metadata carelessly across pipelines can cause hard-to-reproduce issues. For persistent runners, `fetch` is the Runner's built-in mechanism for reusing worktrees.

## 13. Sample Configuration for Multi-Job Pipelines

A sensible pattern is setting a small depth for most jobs and overriding it on jobs that need history:

```yaml
stages:
  - validate
  - test
  - release
  - deploy

variables:
  GIT_STRATEGY: fetch
  GIT_DEPTH: "1"
  GIT_SUBMODULE_STRATEGY: none

lint:
  stage: validate
  script:
    - ./ci/lint.sh

unit_test:
  stage: test
  script:
    - ./ci/unit-test.sh

changed_files:
  stage: validate
  rules:
    - if: '$CI_PIPELINE_SOURCE == "merge_request_event"'
  script:
    - BASE_SHA="${CI_MERGE_REQUEST_TARGET_BRANCH_SHA:-$CI_MERGE_REQUEST_DIFF_BASE_SHA}"
    - git fetch --depth=1 origin "$BASE_SHA"
    - git diff --name-only "$BASE_SHA" HEAD

release_notes:
  stage: release
  variables:
    GIT_DEPTH: "0"
  rules:
    - if: '$CI_COMMIT_TAG'
  script:
    - git describe --tags --always
    - ./ci/generate-release-notes.sh

package:
  stage: release
  script:
    - ./ci/package.sh
  artifacts:
    paths:
      - dist/app.tar.gz
      - deploy/deploy.sh

deploy:
  stage: deploy
  variables:
    GIT_STRATEGY: empty
  needs:
    - job: package
      artifacts: true
  script:
    - ./deploy/deploy.sh dist/app.tar.gz
```

This example demonstrates these principles:

- Lint and unit tests only need source at the pipeline commit, so they use shallow depth `1`.
- The MR job fetches the specific base SHA to compare changes.
- Release notes need tags/history, so they override depth to `0`.
- Deploy needs only artifacts, so it uses `empty` to start with a clean workspace.
- Submodules are disabled by default; only jobs that genuinely need them enable the corresponding strategy.

The example assumes the `package` job produces `dist/app.tar.gz` and includes `deploy/deploy.sh` in its artifacts; those scripts exist and the runner can persist worktrees when using `fetch`. The deploy job uses `empty`, so only files supplied via artifacts/caches are present in the workspace. In real configurations, verify stages and dependencies of `package` to ensure artifacts are downloaded before deploying.

## 14. Choosing a Strategy by Repository Type

| Project type | Typical suitable strategy | What to verify |
| --- | --- | --- |
| Small repository, ephemeral runners | `clone` + `GIT_DEPTH: "1"` | Is cloning even a significant portion of cost? |
| Large repository, runners persist workspaces | `fetch` + shallow depth | Are worktrees reused safely and reliably? |
| Release job generating changelogs | `GIT_DEPTH: "0"` | Are tags and history complete? |
| Monorepo, job builds only one service | Sparse checkout + partial clone if supported by runner/server | Does the job genuinely need only a small slice of the repository? |
| Repository with many submodules | Fetch only needed submodules, small depth, appropriate `--jobs` | Are any dependencies missed or drifting from pinned commits? |
| Repository with many LFS files | Selective LFS object pulls | Are jobs reading real content rather than pointers? |
| Artifact-only deployment job | `GIT_STRATEGY: empty` | Do artifacts contain all required scripts and deliverables? |

There is no single fastest configuration for every runner and every repository. Choose based on what data each job needs, workspace persistence capabilities, and reproducibility requirements.

## 15. Ensuring Correctness and Safety

Checkout optimizations must never cause a pipeline to use the wrong source code or omit needed files.

- Use `fetch` only on runners with isolated workspaces and proper concurrency management.
- Keep default `git clean` unless there is a clear reason and strict control mechanism.
- Do not use `none` if a job needs the current commit without fetching/checking out explicitly.
- Do not lower `GIT_DEPTH` for jobs requiring tags, merge bases, or release history.
- Do not skip LFS objects if tests/scanners need real file contents.
- Keep submodules at pinned commits; avoid `--remote` in reproducible builds.
- Never share `.git` or worktrees across projects/tenants outside the same trust boundary.
- Use artifacts/caches with clear keys and scopes; do not treat cache as a sole trusted data source.
- Pin Git and Runner versions when using native clone flags or newer features.
- After every change, verify commit SHA, submodule revisions, and input files match the pipeline.

## 16. Troubleshooting Slow or Failing Checkouts

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `fetch` is still as slow as `clone` | Runners do not persist worktrees between jobs, or each job gets a different path. | Check executor, builds directory, `GIT_CLONE_PATH`, and concurrency. |
| `fatal: reference is not a tree` or commit cannot be fetched | Ref/commit is no longer available, shallow depth, or unsuitable fetch flags. | Check pipeline SHA, refspec, and try increasing depth or fetching the needed SHA. |
| `git describe` cannot find a tag | Shallow clone lacks needed history/tags. | Set `GIT_DEPTH: "0"` for release jobs or fetch specific tags. |
| `git merge-base` fails or returns incomplete results | Common ancestor lies beyond the shallow boundary. | Fetch additional history or use depth `0` for that job. |
| MR diff lacks base commit | Job only has source commit; target/base SHA has not been fetched. | Fetch `CI_MERGE_REQUEST_DIFF_BASE_SHA` or target SHA with `--depth=1`. |
| Submodule clone is slow | Recursively pulling all submodules or fetching deep history. | Use `normal`, `GIT_SUBMODULE_PATHS`, `GIT_SUBMODULE_DEPTH`, and `--jobs`. |
| Submodule permission denied | `CI_JOB_TOKEN` lacks permission or allowlist is not configured. | Check roles and job-token access on the submodule repository. |
| Build fails because LFS files are pointers | `GIT_LFS_SKIP_SMUDGE` enabled or needed files excluded. | Pull the proper LFS paths before building/testing. |
| Sparse checkout misses source files | Patterns omit needed dependencies or scripts. | Add paths to `git sparse-checkout set` and verify build inputs. |
| Partial clone keeps fetching blobs continuously | Job ultimately reads nearly the entire repository. | Measure how many blobs are actually needed; consider dropping the filter if unhelpful. |
| Job reads stale files | Using `GIT_STRATEGY: none`, `GIT_CHECKOUT: false`, or disabling clean. | Use `fetch`/`clone` properly and verify `git rev-parse HEAD`. |
| Concurrent jobs overwrite the worktree | Identical `GIT_CLONE_PATH` across concurrent jobs. | Include `$CI_CONCURRENT_ID` in the path and check custom build dir settings. |

## 17. Step-by-Step Optimization Workflow

1. Measure source preparation time on key jobs.
2. Determine whether runners can reuse worktrees.
3. Choose `fetch` or `clone` based on runner characteristics.
4. Set `GIT_DEPTH: "1"` for jobs that do not need history.
5. Separate release/versioning jobs that need tags or full history.
6. Fetch only the submodule and LFS paths each job uses.
7. For monorepos, test sparse checkout; add partial clone only if server and Runner support it.
8. Keep workspaces clean and use GitLab cache for dependencies rather than keeping leftover files.
9. Compare before/after timings across multiple runs.
10. Verify commit SHAs, input files, submodule revisions, and test results to ensure correctness.

## 18. Principles for Reducing Checkout Time

- Measure source preparation separately from queue, cache, and build times.
- Use `fetch` when runners persist worktrees; use `clone` when fresh workspaces or ephemeral runners are needed.
- Use `empty` for artifact-only jobs; avoid `none` unless stale sources are strictly controlled.
- Set `GIT_DEPTH` per job; do not force small depths on all jobs if releases need history.
- Fetch just the base commit when an MR job only needs a diff.
- Disable submodules if unused; when needed, limit paths/depth and use sensible parallel updates.
- Pull LFS objects selectively and remember skipped files remain pointers.
- Combine sparse checkout and partial clone for monorepos when it genuinely cuts data transfer.
- Never disable clean or checkout for speed without strict workspace control.
- Preserve enough Git history, artifacts, and caches so pipelines remain reproducible and traceable.

A good checkout strategy downloads only the data a job needs while preserving the exact commit and a clean working environment. Choosing the right `GIT_STRATEGY`, depth, submodules, LFS settings, and file scope can significantly reduce pre-build wait time without sacrificing reproducibility.

## References

- [GitLab Docs: Configure runners — Git strategy, depth, submodules, LFS and clone flags](https://docs.gitlab.com/ci/runners/configure_runners/)
- [GitLab Docs: Using Git submodules with CI/CD](https://docs.gitlab.com/ci/runners/git_submodules/)
- [GitLab Docs: Customize pipeline configuration](https://docs.gitlab.com/ci/pipelines/settings/)
- [Git documentation: git-clone](https://git-scm.com/docs/git-clone)
- [Git documentation: git-sparse-checkout](https://git-scm.com/docs/git-sparse-checkout)
- [Git documentation: partial clone](https://git-scm.com/docs/partial-clone)