# `GIT_DEPTH`, Tags, and History Requirements of Versioning Tools

This lesson belongs to the **Performance and Cost** chapter of the `DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI` module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and deployment environments to automate software delivery safely.

Every GitLab CI job needs to fetch source code onto the Runner before running its script. For large repositories, downloading the entire Git history can increase checkout time, network transfer volume, and Runner disk usage. Git shallow cloning solves this by fetching only part of the commit history. GitLab CI controls checkout depth via the `GIT_DEPTH` variable.

Shallow cloning speeds up jobs that only need the current source code. However, some versioning tools need more than a snapshot: they need previous tags, commit ancestry, merge bases, or change history to compute versions, generate changelogs, analyze blame, or compare branches. If the depth is too small, a job may succeed against the source code yet produce an incorrect version or fail because a required commit or tag cannot be found.

## 1. Git History and Shallow Clones

Git stores history as commits linked to parent commits. Each commit describes the repository state at a point in time and references its preceding commit(s). A tag is a named ref pointing to an object—usually a commit—used to mark milestones such as `v1.4.0` or `release-2026.12`.

A full clone contains the commit history provided by the remote along with fetched refs. A shallow clone contains history only up to a specific boundary. Example:

```bash
git clone --depth 1 https://git.example.com/team/app.git
```

This command fetches the branch head commit and the snapshot needed for it, without fetching the full parent commit chain. The repository is marked as shallow; commands that traverse further back cannot see history beyond that boundary.

`GIT_DEPTH` sets GitLab Runner's clone/fetch depth:

```yaml
variables:
  GIT_DEPTH: "20"
```

With this configuration, the Runner fetches only 20 commits deep via Git shallow fetch. Smaller values reduce downloaded data, but do not guarantee enough history for every tool. Choose depth based on each job's actual requirements rather than assuming 20 commits is always enough.

## 2. How to Set `GIT_DEPTH`

`GIT_DEPTH` can be declared at the pipeline level or job level. A value of `0` requests a full history checkout without shallow cloning.

| Value | Behavior | Typical use cases |
| --- | --- | --- |
| `1` | Fetches very shallow history, essentially a snapshot of the target commit | Lints, unit tests, or builds that do not read history |
| Small number such as `10` or `20` | Fetches a limited number of commits | Routine tests/builds, if tools do not need deep ancestry |
| Larger number | Fetches deeper commit history | Change analysis or tools needing more recent commits |
| `0` | Fetches full history | Release versioning, changelogs, `git describe`, tools needing merge bases or full blame |

Example setting a pipeline-wide default depth:

```yaml
variables:
  GIT_DEPTH: "20"

lint:
  stage: test
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: test
  script:
    - ./scripts/unit-tests.sh
```

If one job needs full history, override the variable at the job level:

```yaml
calculate_release_version:
  stage: release
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - git rev-parse --is-shallow-repository
    - git describe --tags --abbrev=0 "$CI_COMMIT_SHA"
    - ./scripts/calculate-version.sh
```

Job-level variables override the pipeline default. That way, lint/test jobs stay shallow while version calculation gets full history. `GIT_DEPTH` can also be configured in the project's CI/CD settings; check the effective value whenever checkout behavior is unexpected.

## 3. Benefits and Costs of Shallow Clones

Shallow clones generally reduce:

- Git data transferred from the remote to the Runner.
- Checkout duration before the script begins.
- `.git` size inside the temporary workspace.
- I/O and startup time on Runners with limited disk or network bandwidth.

This helps when pipelines have many jobs repeatedly checking out the same repository. However, savings depend on repository size, object count, packfiles, network speed, and Runner caching. Repositories with few commits or large file histories may still take significant download time.

Shallow clones come with functional trade-offs:

- Parent commits beyond the shallow boundary are invisible.
- `git describe` may fail to locate the nearest tag if it lies in truncated history.
- Changelogs based on the previous tag may miss commits.
- `git merge-base` may fail to find a common ancestor if required commits were not fetched.
- Blame analysis tools may report missing history or produce incomplete results.
- Version calculators relying on commit counts or ancestry may miscalculate.

Do not optimize checkout with a depth smaller than your tools require. A fast pipeline that generates a wrong release version or drops commits from a changelog creates higher remediation costs than the checkout time saved.

## 4. Distinguishing Commit History from Tag Refs

Commit history and tag refs are related yet distinct parts:

- **Commit history:** the chain of commits and parent/child links Git traverses backward from the current commit.
- **Tag refs:** names like `v1.2.0` pointing to specific commits/objects.

A job may have the current commit without having prior tags in the local repository. When that happens, `git tag --list` may not show the expected tag or `git describe` may fail to find a version milestone.

To fetch tag refs from the remote, you can run:

```bash
git fetch --tags origin
git tag --list --sort=-version:refname | head -n 10
```

`git fetch --tags` tells Git to fetch tag refs from remote `origin`. However, fetching tag refs alone does not mean full commit ancestry is present. If the needed tag points to a commit beyond the shallow boundary, commands requiring history from that tag to the current commit will still lack data.

For release tools that must determine the previous tag reliably, use `GIT_DEPTH: "0"` and fetch tag refs. Ensure release tags are pushed to the remote and are not arbitrarily deleted or moved.

## 5. `git describe` and the Nearest Tag

`git describe` generates a descriptive name for a commit based on the most recent reachable tag. Example:

```bash
git describe --tags --always
```

Output might look like `v2.3.0-5-g1a2b3c4`, meaning the current commit is five commits ahead of tag `v2.3.0` with the corresponding short SHA. Tools can use this string to display a build version.

By default, `git describe` considers only annotated tags; the `--tags` option includes lightweight tags as well. If a repository uses lightweight tags and `--tags` is omitted, results may not match expectations.

In a shallow clone, the nearest tag may lie beyond fetched history. `git describe` may then fall back to returning a SHA with `--always`, or fail to find a tag if no fallback is specified. Do not use a fallback SHA as an official release version if your release convention requires semantic versioning.

Example checking a release tag:

```bash
git describe --tags --abbrev=0 "$CI_COMMIT_SHA"
```

This command finds the nearest reachable tag from the specified commit. It requires tag refs and sufficient ancestry to reach that tag. For release jobs, check out full history and verify the output before packaging or publishing.

## 6. How Versioning Tools Use Git History

Not every tool needs full history. Requirements depend on how the tool computes its output:

| Tool/task | Git information needed | Impact of shallow clone |
| --- | --- | --- |
| Regular compile/build | Source code at current commit | Usually does not need deep history |
| Unit test/lint | Current source code and configuration | Usually runs fine with small depth |
| `git describe` | Nearest tag and commit ancestry | May miss tag or ancestry |
| Semantic version from tags | Previous tag, commits since tag, and history order | May miscalculate version or miss previous release |
| Release-based changelog | List of commits between two tags | May omit commits outside depth |
| `git log` / `git rev-list --count` | Commits within the analyzed range | Commit count capped by shallow boundary |
| `git merge-base` | Common ancestor of two branches/commits | May fail to find merge base |
| `git blame` / SCM analysis | Line-by-line change history | Blame results may be incomplete |
| `git bisect` | Commit range wide enough to locate offending commit | Cannot traverse missing commits |
| SonarQube SCM blame | SCM history matching analysis scope | Blame analysis may warn or miss data |

Check the documentation for the exact version of the tool you use. Some tools support shallow history settings or scoped analysis; others require a full repository. Do not assume every tool with "version" in its name needs a full clone, nor assume shallow clones are always compatible.

## 7. Semantic Versioning and Release Automation

Release tools often determine the next version from the nearest tag and the commits made since that tag. For instance, a tool might read commit messages following Conventional Commits to decide whether to bump major, minor, or patch.

If a job sees only the last 20 commits while the latest release tag is 80 commits back, the tool may:

- Fail to find the baseline tag to compute the commit range.
- Ignore commits older than the depth cutoff.
- Generate an incomplete changelog.
- Compute a next version inconsistent with release history.

Therefore, release jobs should have full history and tags. Example:

```yaml
release:
  stage: release
  image: node:22-alpine
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - git tag --list --sort=-version:refname | head -n 10
    - npm ci
    - npx semantic-release
  rules:
    - if: '$CI_COMMIT_BRANCH == $CI_DEFAULT_BRANCH'
```

This example assumes the project has configured `semantic-release` with appropriate publish/tag permissions. Release tools may create new tags; run them only on permitted refs and never grant publish credentials to untrusted merge request jobs.

## 8. Generating Changelogs from Tags and Commits

Changelogs typically compare two release milestones. Example:

```bash
PREVIOUS_TAG="$(git describe --tags --abbrev=0 "$CI_COMMIT_BEFORE_SHA")"
git log --pretty=format:'- %s (%h)' "${PREVIOUS_TAG}..${CI_COMMIT_SHA}"
```

This snippet illustrates finding the nearest reachable tag from the previous commit and listing commits after that tag up to the current commit. In real pipelines, handle cases where `CI_COMMIT_BEFORE_SHA` is empty or an all-zero SHA, such as the first pipeline on a branch, tag pipelines, or pipelines from other sources. You can use the latest release tag on the default branch as a baseline per project policy.

If the previous tag cannot be determined, fail the job with a clear message or apply a predefined bootstrap rule. Never silently generate an empty changelog and publish as if full analysis occurred.

## 9. Merge Bases and Branch Comparisons

Some jobs need to find the nearest common ancestor between source and target branches. `git merge-base` finds the common ancestor of two commits.

Example in a merge request pipeline:

```bash
if [ -n "${CI_MERGE_REQUEST_DIFF_BASE_SHA:-}" ]; then
  git cat-file -e "${CI_MERGE_REQUEST_DIFF_BASE_SHA}^{commit}"
  git diff --name-only \
    "$CI_MERGE_REQUEST_DIFF_BASE_SHA" \
    "$CI_COMMIT_SHA"
fi
```

`CI_MERGE_REQUEST_DIFF_BASE_SHA` is the merge request diff base commit. `git cat-file -e` verifies the commit object exists locally before diffing. If the object is absent due to a shallow boundary, the job must fetch/deepen history or use full history as needed.

If a script computes the merge base itself via `git merge-base`, ensure both branches/commits have been fetched and the common ancestor is present in the repository. Fetching only the source branch head may not be sufficient.

## 10. Tag Pipelines and `CI_COMMIT_TAG`

When a pipeline is triggered by a Git tag, GitLab provides `CI_COMMIT_TAG` with the tag name. `CI_COMMIT_SHA` points to the commit the tag pipeline is building.

Example:

```yaml
package_release:
  stage: package
  variables:
    GIT_DEPTH: "0"
  script:
    - test -n "$CI_COMMIT_TAG"
    - git fetch --tags origin
    - git tag --points-at "$CI_COMMIT_SHA"
    - ./scripts/package.sh "$CI_COMMIT_TAG"
  rules:
    - if: '$CI_COMMIT_TAG'
```

This job runs only in tag pipelines. `git tag --points-at` lists tags pointing directly to the current commit. If multiple tags point to the same commit, the script should apply a deterministic tag-selection rule.

Never infer a release tag from a branch name. Tags and branches are distinct ref types with separate protection rules and lifecycles. If a pipeline must verify tag signatures, fetch tags, inspect tag objects, and verify signatures against your organization's trust store/key policy.

## 11. When to Fetch Tags vs. Full History

Choose the smallest measure that satisfies requirements:

| Need | Recommended approach |
| --- | --- |
| Job only builds/tests current source | Keep `GIT_DEPTH` small |
| Job lists existing tags without walking history | `git fetch --tags origin`; verify needed tags exist |
| `git describe` needs prior tag and full ancestry | Use `GIT_DEPTH: "0"`, fetch tags |
| Changelog/semantic version relies on all commits since prior release | Use full history and tag refs |
| Job needs merge base beyond depth | Fetch both refs and deepen/unshallow, or use full history |
| SCM tool requires full blame | Use full history per tool documentation |

Fetching tag refs does not always replace full history. Conversely, if a tool only needs one known tag and the target commit falls within the shallow boundary, fetching that tag alone may suffice. Verify with Git commands rather than guessing from a successful pipeline checkout.

## 12. Expanding a Shallow Repository in a Script

If `GIT_DEPTH` cannot be configured at the job level, you can unshallow the repository in the script after Runner checkout. Example:

```bash
if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
  git fetch --unshallow --tags origin
else
  git fetch --tags origin
fi
```

`git fetch --unshallow` asks the remote for missing history and converts the repository out of shallow state. This requires an accessible `origin` remote, valid fetch credentials, and server support for fetching full history. It also adds download work while the script is running.

For critical release jobs, prefer setting `GIT_DEPTH: "0"` before checkout so the Runner fetches the right history upfront. Expanding inside scripts fits jobs that check depth dynamically or recover from special cases.

## 13. Inspecting the Repository Inside a Job

Before calling versioning tools, you can add a diagnostic step:

```bash
echo "Commit: $(git rev-parse HEAD)"
echo "Shallow: $(git rev-parse --is-shallow-repository)"
echo "Recent commits:"
git log -5 --oneline --decorate
echo "Available tags:"
git tag --list --sort=-version:refname | head -n 10
```

If you need a specific tag:

```bash
git show-ref --verify "refs/tags/v2.3.0"
git cat-file -e "v2.3.0^{commit}"
```

These two commands check the tag ref and the commit it points to. For annotated tags, the ref points to a tag object, while `^{commit}` peels the tag to its target commit.

Do not dump the entire history or every tag to production logs in very large repositories; log only what is needed for diagnostics. Logs must also never expose remote URLs containing embedded credentials or tokens.

## 14. Combining `GIT_DEPTH` with `GIT_STRATEGY`

`GIT_STRATEGY` controls how the Runner obtains source code; `GIT_DEPTH` controls history depth. They serve different purposes:

| Variable | Common values | Meaning |
| --- | --- | --- |
| `GIT_STRATEGY` | `clone` | Creates a fresh working copy before running the job |
| `GIT_STRATEGY` | `fetch` | Reuses the working copy and fetches changes; often faster when workspaces persist |
| `GIT_STRATEGY` | `none` | Skips Runner Git checkout; job is responsible for source |
| `GIT_DEPTH` | `1`, `20`, `0` | Depth of Git history fetched |

Example:

```yaml
release_history:
  stage: release
  variables:
    GIT_STRATEGY: "clone"
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - ./scripts/create-release-notes.sh
```

`clone` can be useful when you want a guaranteed fresh working copy and want to avoid reusing stale shallow state. In return, creating a new working copy every time can take more time and data than `fetch`. Often `GIT_DEPTH: "0"` alone is enough; use `clone` when workspace state or Runner fetch behavior warrants it.

`GIT_STRATEGY: none` is unsuitable for jobs needing Git history unless the script sets up the full repository and verifies the source itself. Never set `none` for speed and assume `git describe` will still work.

## 15. Submodules Have Their Own Depth

If a repository uses Git submodules, submodule depth can be controlled with `GIT_SUBMODULE_DEPTH`. Do not assume `GIT_DEPTH` automatically sets the right depth for all child repositories.

Example:

```yaml
variables:
  GIT_DEPTH: "20"
  GIT_SUBMODULE_STRATEGY: recursive
  GIT_SUBMODULE_DEPTH: "5"
```

`GIT_SUBMODULE_STRATEGY` determines whether the Runner fetches submodules and whether it recurses into nested submodules. If a versioning tool needs submodule history or tags, verify depth and tag refs inside each submodule separately. If submodules are used only as source snapshots, a small depth is usually sufficient.

## 16. Impact on SonarQube and SCM Analysis

Some code-analysis tools use Git history to determine blame, authorship, and line-level changes. SonarQube can warn on shallow checkouts because it cannot obtain full SCM blame, which can leave analysis features or change reporting incomplete.

If the scanner requires a full clone, configure that scan job specifically:

```yaml
sonarqube_scan:
  stage: analyze
  variables:
    GIT_DEPTH: "0"
  script:
    - ./mvnw --batch-mode verify sonar:sonar
```

Verify the requirements of your SonarScanner/SonarQube version and SCM exclusion settings. Not every analysis requires full history, but if the scanner warns about shallow clones or missing blame, increase depth according to the official guidance for your version.

## 17. Structuring Depth by Job Type

A pipeline can combine depths across jobs:

```yaml
variables:
  GIT_DEPTH: "20"

stages:
  - verify
  - analyze
  - release

lint:
  stage: verify
  script:
    - ./scripts/lint.sh

unit_tests:
  stage: verify
  script:
    - ./scripts/test.sh

sonarqube_scan:
  stage: analyze
  variables:
    GIT_DEPTH: "0"
  script:
    - ./scripts/sonar-scan.sh

release_notes:
  stage: release
  variables:
    GIT_DEPTH: "0"
  script:
    - git fetch --tags origin
    - ./scripts/generate-changelog.sh
```

Lint and unit tests use a small depth because they only need current source. Sonar scan and release notes use full history because they need SCM metadata. This split balances checkout speed with each tool's accuracy requirements.

If multiple jobs need full history, consider having one job prepare metadata (such as a changelog or version manifest) and pass the result via artifacts. However, never pass along a version computed from an invalid shallow history; the metadata-generating job itself still needs full history and tags.

## 18. Common Errors and Fixes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `git describe` cannot find a tag | Tag refs were not fetched, or the tag lies beyond shallow history | `git fetch --tags origin`; use `GIT_DEPTH: "0"` if ancestry is needed |
| Changelog is missing commits | Depth is smaller than the gap between two releases | Increase depth sufficiently or use full history |
| Semantic version does not bump properly | Tool cannot see the prior tag or relevant commits | Check out full history, fetch tags, and verify release milestones |
| `git merge-base` returns no result | Missing source/target branch commits or shallow boundary cut the ancestor | Fetch both refs and deepen/unshallow |
| SonarQube warns about shallow clone | Scanner lacks sufficient SCM history/blame | Set `GIT_DEPTH: "0"` on the scan job if required by your version |
| `git log --since` returns partial results | History is truncated by depth | Increase depth to cover the time window or use full history |
| Tag pipeline cannot see the tag | Tag ref is missing locally or remote fetch is restricted | Fetch tags, inspect `git show-ref`, and check remote access |
| Release job gets slower after setting depth 0 | Full history transfers more objects | Set full depth only on jobs that need it; optimize network/cache and repository size |
| Submodule lacks history | `GIT_SUBMODULE_DEPTH` is too small or strategy is inappropriate | Configure submodule depth and strategy explicitly |
| `git fetch --unshallow` fails | Repository is not shallow, remote is unreachable, or server denies history | Check `git rev-parse --is-shallow-repository`, remote, and fetch permissions |

## 19. Workflow for Choosing `GIT_DEPTH`

When designing a pipeline, follow this sequence:

1. List all jobs and the tools executed in each job.
2. Determine whether each tool needs only current source or requires tags, commit ancestry, merge bases, blame, or changelogs.
3. Check the history requirements for your exact tool version.
4. Set a small depth for jobs not needing history; use `0` for jobs needing full history.
5. For tag-dependent jobs, fetch tag refs explicitly and verify required tags exist.
6. Add diagnostic checks for `git rev-parse --is-shallow-repository`, tags, and commits when needed.
7. Verify version/changelog outputs on tag pipelines and merge request pipelines.
8. Monitor checkout times and tune depth after confirming correctness.

Do not blindly raise depth if the real problem is simply unfetched tags. Conversely, do not just fetch tags if the tool requires truncated commit ancestry. Identify which piece of Git data is missing before picking a fix.

## 20. Self-Check Scenarios

**Scenario 1:** A lint job only needs source code at the current commit. Does it need `GIT_DEPTH: "0"`?

**Answer:** Usually no. A small depth can reduce checkout time and data transfer as long as scripts and tools do not need history.

**Scenario 2:** A release job runs `git describe --tags` and cannot find the previous tag even though the current commit checked out fine. What should you check?

**Answer:** Check tag refs with `git tag --list`, fetch tags with `git fetch --tags origin`, and check whether the repository is shallow with `git rev-parse --is-shallow-repository`. If the tag lies outside shallow history, use `GIT_DEPTH: "0"`.

**Scenario 3:** Why might `git fetch --tags` not solve every shallow clone failure?

**Answer:** Fetching tag refs only downloads tag names and directly referenced objects; the shallow boundary can still truncate commit ancestry needed to walk from the current commit to the tag or merge base. Tools needing full ancestry must fetch more history or use a full clone.

**Scenario 4:** A pipeline has lint, unit tests, a SonarQube scan, and release changelog generation. How should depth be configured?

**Answer:** Lint and unit tests can use a small depth. SonarQube scan and release changelog should follow tool SCM/tag requirements; if full history is needed, override `GIT_DEPTH: "0"` on those two jobs.

**Scenario 5:** After setting `GIT_DEPTH: "0"`, the release job still cannot find a tag. What causes should be investigated?

**Answer:** Check whether the tag was pushed to the remote, whether the job fetches tag refs, whether `origin` and access permissions are correct, whether the tag points to a relevant commit, and whether scripts filter tag patterns incorrectly.

## Conclusion

`GIT_DEPTH` controls how much Git history GitLab Runner retrieves. Small depths speed up checkouts and reduce data transfer for build/test jobs; `GIT_DEPTH: "0"` provides full history for tools needing tags, ancestry, merge bases, blame, semantic versioning, or changelogs. Tag refs and commit history are two separate things: `git fetch --tags` retrieves tags, yet does not always restore ancestry cut off by a shallow boundary. Set depth per job, verify shallow status and tags in the pipeline, and balance performance with versioning accuracy.