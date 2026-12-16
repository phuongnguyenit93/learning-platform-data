# Missing Git Metadata and Inaccurate New Code Detection

In continuous code quality inspection, a scanner does not just read source file contents. To link findings to change history, identify new lines, assign authors, and analyze pull requests (PRs), tools typically need metadata from the source control management (SCM) system, especially Git. If CI checks out insufficient history, omits the target branch, loses the `.git` directory, or runs the scanner on a source copy stripped of metadata, analysis results can lack critical information or misidentify new code scope.

Common consequences include old findings being treated as new, new findings failing to count under New Code, blame failing to identify authors, PR decoration mismatching the diff, or coverage linking to the wrong files. These distortions directly impact Quality Gates and review decisions. Therefore, ensure the scanner receives the right repository, revision, required history, branches/refs, and baseline before interpreting metrics.

## 1. What Is Git Metadata and Why Does the Scanner Need It?

Git metadata is the data Git stores to describe repository history and structure, including commits, parent commits, branches, tags, refs, authors, committers, timestamps, file paths, and relationships between revisions. Most of this metadata resides in the `.git` directory.

Key information for quality analysis includes:

- **HEAD/commit SHA:** pinpoints the exact revision under analysis.
- **Commit history:** shows which files and lines were added, modified, or deleted across commits.
- **Branches and remote refs:** identify source branch, target branch, and comparable revisions.
- **Merge base:** identifies the common ancestor used to compute diffs between source and target branches.
- **Git blame:** links each current line to the commit that created or last modified it.
- **Tags/releases:** provide version anchors for baseline definitions in certain workflows.
- **Author/committer identity:** supports history traceability and displaying who modified code.

Scanners can use SCM metadata to detect new lines, link findings to revisions, attribute line authors, and analyze changes in PRs. Exact usage depends on the analyzer, version, branch/PR analysis type, and project configuration.

### Source Code and Git Metadata Are Two Different Things

A directory full of `.java`, `.ts`, or `.py` files is not necessarily a complete Git checkout. Simply copying sources into a temporary folder, downloading a source archive from the web, or placing sources in a container without `.git` lets the scanner read code, yet prevents accessing history.

Consequently, verify not only that source files exist, but also that the scanner runs in a workspace containing Git metadata matching the exact revision.

## 2. Where Is Git Metadata Used?

| Activity | Related Git metadata | If missing or wrong |
|---|---|---|
| Revision identification | HEAD and commit SHA | Reports may attach to the wrong commit or become hard to trace |
| New code detection | Diff, merge base, branch refs, baseline | New Code scope may be inaccurate or undetermined |
| Blame/author attribution | Commit history and author metadata | Line authors cannot be identified or blame info is lost |
| PR analysis | Source branch, target branch, PR metadata, and diff | PR analysis lacks proper context or fails to produce PR results |
| Inline findings | File path, line, and diff side | Findings may fail to attach to the right lines in PRs |
| Historical comparison | Branch, tag, commit, and analysis baseline | Metrics across runs cannot be reliably compared |
| Coverage mapping | Revision and corresponding source paths | Coverage reports may mismatch analyzed files |

Git metadata does not decide everything on its own. For example, New Code definitions also depend on baseline settings in the quality platform. However, if Git data is incomplete, the platform struggles to identify the exact changes to which that definition applies.

## 3. Shallow Clones and Their Impact on History

To speed up CI, some platforms fetch only a few recent commits rather than full history. This checkout mode is called a **shallow clone**.

For example, checking out with a depth of one commit may fetch only the current revision and minimal repository state. While sufficient for simple build/test runs, it can lack parent history, merge bases, or commits needed for blame.

### Signs of a Shallow Clone

Check with:

```bash
git rev-parse --is-shallow-repository
```

Returning `true` indicates the current repository is shallow. Returning `false` indicates it is not marked shallow, though you must still verify required branches/refs and history actually exist.

### Why Small Depths Cause Skew

- `git blame` cannot trace commits older than the fetched history window.
- Merge base with the target branch may be unavailable.
- The scanner cannot accurately distinguish legacy lines from new lines.
- Some findings lack author attribution or SCM metadata.
- PR analysis may fail to generate accurate diffs if the target ref was not fetched.
- Reference-branch or history-based New Code definitions may not work as expected.

Not every analysis type requires the entire repository history. However, for PR analysis and blame/diff-driven tools, full history or at least sufficient commits and refs is generally the safer setup. Follow your scanner's documentation.

### Configuring Full-History Checkout

GitHub Actions example:

```yaml
steps:
  - name: Checkout
    uses: actions/checkout@v4
    with:
      fetch-depth: 0
```

`fetch-depth: 0` requests checking out full history per the action's configuration. Pin action versions per repository policy and update in a controlled manner.

GitLab CI example:

```yaml
variables:
  GIT_DEPTH: "0"
```

This setting instructs the runner not to limit clone depth via the configuration variable above. Check for project/group/runner overrides and checkout logs to verify actual behavior.

If a full clone is too slow, fetch the target branch and enough history for merge base/blame per scanner guidance. Do not arbitrarily bump depth and assume it suffices; verify required refs and commits directly.

## 4. Missing Branch or Remote Refs

A CI job might check out the source branch without fetching the PR's target branch. Source files and the current commit exist, yet the scanner lacks enough information to compare both sides.

For instance, a PR from `feature/order-validation` into `main`. If the runner fetches only the feature branch without `origin/main`, determining the merge base can fail or the platform may fail to recognize the target branch properly.

### Inspecting Available Refs

```bash
git branch --show-current
git branch -a
git show-ref --heads --tags
git remote -v
```

In CI, HEAD is frequently in a detached HEAD state; this is not automatically an error. What matters is having the exact commit SHA and required refs/metadata for analysis. Do not force runners to always create local branches if the CI platform intentionally checks out a specific commit.

### Fetching the Target Branch

Example with remote `origin` and target branch `main`:

```bash
git fetch --no-tags origin \
  +refs/heads/main:refs/remotes/origin/main
```

Then check the merge base:

```bash
git merge-base HEAD origin/main
```

If the command fails to return a valid commit, check remote name, branch name, fetch permissions, shallow history, and whether the source branch actually descends from that target branch.

In PR pipelines, retrieve the target branch from PR metadata or CI context rather than hardcoding `main` if the repository uses multiple target branches like `develop`, `release/*`, or support branches.

## 5. Merge Base and Determining Changed Code

The merge base is the closest common ancestor commit between two revisions. It is typically used to determine changes on the source branch relative to the target branch.

Example:

```text
A---B---C---D  origin/main
     \
      E---F    feature/order-validation (HEAD)
```

In this diagram, `B` can be the merge base between `origin/main` and `feature/order-validation`. Feature branch changes are evaluated relative to the appropriate common ancestor, according to how the platform constructs diffs.

If commit `B` or the target ref is missing, Git cannot compute an accurate merge base. If the target branch has advanced and the pipeline accidentally uses another revision, diffs and New Code scopes can also diverge.

### Diagnostic Commands

```bash
git merge-base HEAD origin/main
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD
```

The triple-dot syntax in `git diff base...head` uses the merge base to compare changes from the common ancestor to HEAD. Understand how your SCM/CI platform computes diffs, as some platforms construct merge commits or synthetic merge refs; avoid replacing official PR metadata with ad-hoc diff commands if the scanner expects a different integration model.

## 6. Git Blame and Attribution

`git blame` identifies the most recent commit responsible for each line in a file based on available history. Analyzers can use this data to link issues to line authors or detect modified lines.

Example:

```bash
git blame -L 20,35 -- src/main/java/com/example/OrderService.java
```

This displays commit and author info for the specified lines. If a file is new, history is truncated, files were copied/renamed, or `.git` is missing, blame output may be incomplete.

### Common Causes of Missing Blame

- Shallow clone lacks required older commits.
- `.git` was omitted from the workspace where the scanner runs.
- Scanner runs from a directory other than the repository root.
- File was newly created or moved, with insufficient rename history.
- Sparse checkout lacks files or history needed for analysis.
- Files were generated during build and have no Git history.
- Author metadata is missing or inconsistent.

Missing blame does not mean the source code has bugs. It is missing SCM data, yet it can degrade author attribution, issue triage, and change detection. Resolve metadata issues before drawing conclusions about code quality.

## 7. New Code Detection and Baselines

**New Code** is the scope of code considered new under a project's or analysis process's definition. New Code can be defined using PR diffs, reference branches, previous versions, analysis milestones, or time periods depending on the platform and configuration.

Key concepts to distinguish:

- **Source revision:** specific commit under analysis.
- **Target/reference branch:** branch compared against the development branch.
- **Merge base:** common ancestor used to compute diffs between two branches.
- **New Code definition:** rule determining the scope of new code.
- **Baseline analysis:** analysis result or milestone serving as the reference point.

Some platforms support New Code by previous version, reference branch, start date, or specific analysis. Option names and behaviors vary across products/versions. Confirm the active configuration rather than assuming every project uses the same baseline.

### Why Can New Code Be Misidentified?

1. Target branch was not fetched or has the wrong name.
2. Merge base does not exist due to a shallow clone.
3. CI analyzes a different commit than the PR commit.
4. Scanner did not receive PR or branch metadata.
5. New Code definition points to an outdated baseline.
6. Project rename/restructure broke repository or source path mappings.
7. Source files were copied to another workspace without `.git`.
8. Analysis ran on a merge commit or synthetic ref incompatible with integration expectations.

### Example of Misclassification

Suppose `main` already had a finding from last month. A new PR modifies only another file. If the scanner lacks sufficient history or the baseline is misconfigured, the old finding may be classified as New Code. The Quality Gate may fail even though the PR did not introduce that finding.

Conversely, if new changes are not compared against the exact target branch, a newly introduced finding may be treated as legacy debt and escape gate conditions on new code.

## 8. PR Metadata Must Match the Analyzed Revision

For PR analysis, scanners or CI integrations typically need:

- PR/MR key or ID.
- Source branch.
- Target/base branch.
- Commit SHA of the source revision.
- Repository/project identity.
- Merge base or equivalent SCM data.

Some CI integrations auto-detect metadata from environment variables. If running the scanner in a separate job/container, metadata might not carry over. When configuring manually, pull values from CI context and follow documentation for your exact scanner/server version.

Conceptual configuration example:

```text
PULL_REQUEST_ID=128
SOURCE_BRANCH=feature/order-validation
TARGET_BRANCH=main
SOURCE_COMMIT_SHA=4a9c21e...
```

These are illustrative variable names, not standard variables for any CI platform. Do not invent PR IDs or branch names by guesswork; use metadata supplied by the SCM/CI system.

### Avoiding Analyzing the Wrong Commit

A pipeline may run multiple jobs or retries. Ensure build, tests, coverage, and scanner all operate on the same commit SHA. If the scanner runs on `HEAD` after a script checked out or updated another branch, reports may no longer match test reports.

Logging the SHA and adding it to report metadata aids verification:

```bash
git rev-parse HEAD
git status --short
```

If the working tree has uncommitted changes, understand whether they come from code generation, a patch step, or checkout behavior. Reports must accurately reflect the analyzed source.

## 9. Git Metadata in Containers and Temporary Workspaces

A frequent mistake is checking out the repository on the runner, then copying sources into a container or temporary folder to run the scanner. Copying only `src/` and build files while omitting `.git` strips the scanner of history.

Common scenarios:

- Docker build context excludes `.git` via `.dockerignore`.
- Scanner runs in a container mounting only the source directory.
- Source artifacts are extracted from an archive instead of a Git checkout.
- Build job and analysis job run on different runners transferring only compiled class artifacts.
- Workspace is wiped or recreated before the analysis step.
- Sparse checkout omits files or history required for analysis.

### How to Handle It

- Run the scanner in a checkout retaining `.git` whenever the scanner needs SCM metadata.
- If running in a container, mount the repository and metadata safely, or check out the exact revision inside the container.
- Preserve repository root and source path mappings.
- Do not assume an extracted source archive can substitute for a Git checkout.
- If build and scan run in separate jobs, transfer metadata/reports properly or check out the exact same commit SHA.
- Do not bake credentials or sensitive files in `.git` into release images; provide needed metadata solely to analysis jobs with proper permissions.

## 10. Source Path Mapping and Coverage Reports

Coverage reports record source paths relative to the report-producing environment. For instance, the test job runs in `/builds/group/project` while the scanner runs in `/workspace/app`. If paths in the report mismatch the source root recognized by the scanner, coverage may fail to attach to corresponding files.

Git metadata and source path mapping are related but distinct:

- Git identifies revisions, file paths, and history.
- Coverage reports describe files/lines executed during tests.
- The scanner links reports to workspace source files.
- New Code definitions determine the changed scope where metrics apply.

If any mapping is wrong, new code coverage may be missing or inaccurate.

### Checking Paths

- Inspect XML reports to see how source paths are written.
- Confirm the scanner runs from the exact repository root.
- Check source directories and test directories.
- Verify files referenced in reports exist in the current checkout.
- Avoid generating reports from one commit and importing them into another commit's analysis.
- Keep path mapping configuration under build/CI control and review whenever workspaces change.

## 11. Useful Git Commands for Diagnostics

Run these commands inside the exact workspace the scanner will use.

```bash
# Confirm inside a Git repository
git rev-parse --is-inside-work-tree

# Confirm current revision
git rev-parse HEAD

# Check shallow clone
git rev-parse --is-shallow-repository

# View available branches and remote refs
git branch -a
git remote -v

# Check if target branch was fetched
git show-ref --verify refs/remotes/origin/main

# Check merge base with target branch
git merge-base HEAD origin/main

# View diff and changed file list
git diff --stat origin/main...HEAD
git diff --name-status origin/main...HEAD

# Check blame on a source region
git blame -L 20,35 -- src/main/java/com/example/OrderService.java
```

Substitute `origin/main` with the PR's actual remote/branch. A failing command may be due to an unfetched ref, a different branch name, or missing repository history; do not jump to concluding the Git repository is corrupted.

### Quick Diagnostic Table

| Symptom | Likely cause | Next check |
|---|---|---|
| `is-inside-work-tree` returns false | Scanner is outside repository or workspace lacks `.git` | Check working directory and mount/copy steps |
| `is-shallow-repository` returns true | Checkout depth was limited | Check checkout config and fetch history |
| `origin/main` not found | Target branch unfetched or different remote | Check PR metadata, remote, and refspec |
| `merge-base` returns nothing | Missing history or branches lack expected common ancestor | Fetch target and sufficient history, verify right repo |
| `git blame` fails to trace lines | Missing history, new file, or wrong path | Check commit history, path, and clone depth |
| Old findings appear as new | Wrong baseline or diff | Compare target SHA, merge base, and New Code definition |
| Coverage mismatches files | Inconsistent report path/source root/revision | Check XML and scanner logs |
| PR analysis lacks PR info | Missing PR metadata or scanner lacks CI context | Check integration and PR parameters per version |

## 12. Example CI Configurations to Preserve Git Metadata

### GitHub Actions

```yaml
steps:
  - name: Checkout repository
    uses: actions/checkout@v4
    with:
      fetch-depth: 0

  - name: Verify Git metadata
    run: |
      git rev-parse --is-inside-work-tree
      git rev-parse HEAD
      git rev-parse --is-shallow-repository
      git branch -a

  - name: Build and test
    run: ./mvnw -B clean verify

  - name: Run quality analysis
    run: ./mvnw -B sonar:sonar
```

This is an illustrative example. Action and Maven scanner plugin versions must be pinned per project policy; goals and analysis settings must be compatible with the server. CI integrations may auto-detect PR metadata when triggered under proper events/contexts. If the scanner runs in a separate job, ensure metadata is transferred and the same commit is checked out.

### GitLab CI

```yaml
variables:
  GIT_DEPTH: "0"

quality-analysis:
  stage: analyze
  script:
    - git rev-parse --is-inside-work-tree
    - git rev-parse HEAD
    - git branch -a
    - ./mvnw -B clean verify sonar:sonar
```

This is also a general example. Confirm the runner fetches the target branch and required refs, and check whether `GIT_DEPTH` is overridden by higher-level settings. In multi-stage/multi-job pipelines, each job needs the proper workspace and metadata.

### Do Not Hardcode Fetch Commands for Every PR

In general pipelines, the target branch can vary. Read the target branch from event/PR metadata, validate that value, and fetch the matching ref. Never concatenate untrusted inputs directly into shell commands; use proper quoting and platform-native APIs/checkout actions.

## 13. Detached HEAD Does Not Mean Missing Git Metadata

CI systems commonly check out a commit SHA directly, leaving HEAD in a detached state. This is normal behavior: runners do not need a local branch to build a specific commit.

Detached HEAD simply means HEAD does not point to a local branch. It does not erase commit history or `.git`. As long as the commit, refs, target branch, and PR metadata remain intact, the scanner can analyze normally.

When investigating, check required data instead of mechanically creating a local branch:

- Does `git rev-parse HEAD` match the source commit?
- Does the repository have `.git` and required history?
- Is the target branch/ref available?
- Can the merge base be determined?
- Is PR metadata supplied to the scanner?

## 14. Inconsistent Author Identity and Blame

Git commits can store different author and committer fields. Commit emails may also differ from SCM account emails. This affects how authors are displayed or how ownership is linked on some platforms.

Causes include:

- Developer machines using personal emails instead of organizational emails.
- Commits created by bots or automation.
- Repositories imported from another SCM system.
- Rewritten history or squash merges.
- `.mailmap` or identity mapping configurations not applied in relevant tools.

Inspect commit details with:

```bash
git log -n 5 --format="%h %an <%ae> | %cn <%ce>"
```

Standardize email/identity rules across commits and SCM accounts. Do not rewrite published history just to change attribution without evaluating impact; handle mapping at the platform or import process layer as appropriate.

## 15. When Can SCM Integration Be Disabled?

Some analyzers allow disabling or bypassing SCM integration. This can be useful for source archives, auto-generated code, or scenarios lacking repository metadata. However, for branch/PR analysis and New Code detection, disabling SCM degrades accuracy or breaks functionality.

Consider this only when:

- Source genuinely has no Git history and cannot be checked out from a repository.
- Analysis scope is auto-generated code or artifacts lacking relevant history.
- The platform offers an alternate configuration to supply required revision/baseline.
- The team understands which features are impacted and accepts those limitations.

Never disable SCM solely to silence blame warnings or force a pipeline green. First fix checkout, history fetching, branch refs, or workspace paths. If SCM must be bypassed, document scope, impact, and owner.

## 16. Investigation Workflow for New Code Discrepancies

When a Quality Gate reports anomalous findings or coverage on New Code, investigate in order:

1. **Identify revision:** retrieve the commit SHA the scanner actually analyzed.
2. **Verify workspace:** check whether the scanner ran in a repository containing `.git` or just a source copy.
3. **Check history:** verify whether the repository is shallow and required commits exist.
4. **Check refs:** confirm source branch, target branch, and remote refs.
5. **Check merge base:** compare diffs against the PR's exact target branch.
6. **Check PR metadata:** verify PR ID, source/target branches, and CI event.
7. **Check New Code definition:** confirm baseline/reference branch/previous version per project settings.
8. **Check blame:** test `git blame` on files with anomalous findings.
9. **Check report paths:** ensure coverage and scanner use identical source revisions/paths.
10. **Re-run analysis:** after fixing checkout/metadata, re-analyze the exact revision to compare results.

Do not triage findings or alter Quality Gates before determining why SCM data is wrong. If the baseline is wrong, adjusting rules or thresholds hides the problem rather than fixing the data source.

## 17. Example: Old Findings Treated as New Due to Missing Target Branch

A PR from `feature/payment-retry` into `main` was checked out by CI with depth one. The job had the new source code, yet failed to fetch `origin/main`. The scanner could not determine the expected merge base. The resulting report placed several historical issues in modified files under New Code.

Team investigation:

1. `git rev-parse --is-shallow-repository` returned `true`.
2. `git branch -a` lacked `origin/main`.
3. `git merge-base HEAD origin/main` failed because the ref did not exist.
4. CI was configured to fetch full history and the target branch from PR metadata.
5. The scanner re-ran on the exact same commit SHA.
6. Findings were reclassified per actual diff; the gate accurately reflected new changes.

This example shows a gate failure can originate from missing Git data rather than the PR introducing every reported finding.

## 18. Checklist for Reliable Git Metadata and New Code

- [ ] Scanner runs inside a workspace containing `.git` of the right repository.
- [ ] `git rev-parse HEAD` matches the PR/pipeline commit SHA.
- [ ] Checked for shallow clones and fetched sufficient history.
- [ ] Source branch and target branch/ref come from official metadata.
- [ ] Target branch is fetched into the remote ref used by the scanner or CI.
- [ ] `git merge-base` identifies an appropriate common ancestor.
- [ ] Git blame succeeds on files to be analyzed, or omissions are explained.
- [ ] CI does not copy sources into another workspace while dropping `.git` before scanning.
- [ ] Scanner receives accurate PR ID, source branch, target branch, and revision if explicit declaration is needed.
- [ ] Project's New Code definition/baseline is verified.
- [ ] Build, tests, coverage reports, and scanner share the exact commit SHA.
- [ ] Source paths in coverage reports match analysis source roots.
- [ ] Detached HEAD is evaluated properly, not mistaken for missing metadata.
- [ ] Author identities and commit emails align with SCM policy.
- [ ] After fixing checkout/metadata, analysis was re-run and results compared.

## Conclusion

Accurate new code detection depends on combining source revision, Git history, branch refs, merge base, PR metadata, and the quality platform's baseline definition. Shallow clones, missing target branches, lost `.git` directories, running scanners on source copies, or mismatched PR metadata can all skew findings, blame, and New Code. When CI checks out sufficient data, verifies HEAD/refs/merge base, keeps the scanner in the right workspace, and ties reports to the exact commit SHA, teams can place much greater trust in coverage, findings, and Quality Gates on new code. When results look anomalous, inspect SCM metadata before changing rules or quality thresholds.
