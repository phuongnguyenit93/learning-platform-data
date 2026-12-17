# Checking Checkout References and Avoiding Building the Wrong Source

A pipeline only produces a verifiable build when it knows exactly which source code was fetched and executed. The same workflow can run on push, pull request, tag, schedule, or manual trigger; each event type can provide different refs and commits. If a workflow relies on a default branch name, checks out the wrong repository, uses a mutable tag, or pulls artifacts from another run, the build result may not correspond to the reviewed change.

In the **Verifiable Builds** section of module `DEVSECOPS_PIPELINE_SECURITY`, this lesson focuses on **checking checkout references and avoiding building the wrong source**. The module scope covers securing the entire CI/CD pipeline from source code and workflow definitions to runners, dependencies, secrets, and release artifacts. Therefore, it is necessary to clearly identify the repository, ref, commit SHA, and event context; verify the actual checkout; and then bind the exact source to test results, provenance, and release artifacts.

## 1. Why Must Checkout Source Be Verified?

Checkout is the step that brings source code into the execution environment. If this step pulls the wrong source, every subsequent step might succeed while producing evidence for a commit other than the intended one. A scanner could report clean for old code, tests could run on the base branch instead of the pull request change, or a publish job could package an artifact built from a moved tag.

Common consequences:

- **Building the wrong commit:** the workflow pulls code at the head of the branch at runtime instead of the specific commit that triggered the workflow.
- **Confusing merge ref and head ref:** a pull request can be tested on the synthesized merge commit or on the contributor branch's individual commit. The two choices answer different questions.
- **Wrong repository:** defaulting to checking out the current repository when the workflow needs to pull a different source repository or a specific fork.
- **Misunderstanding event context:** jobs triggered by `workflow_run`, `pull_request_target`, or `workflow_dispatch` may have `github.sha` and `github.ref` values different from what the workflow author assumed.
- **Using mutable refs:** branches and tags are reference names; they can point to different commits over time.
- **Missing history or tags:** shallow checkouts can cause version verification, merge-base, or tag ancestry checks to fail or reach incomplete conclusions.
- **Overlooking secondary sources:** submodules, Git LFS, or external download scripts can add content not recorded in the main source commit.

A reproducible build must record at minimum: source repository, full commit SHA, trigger ref/event, workflow revision, secondary sources, and output artifact digest.

## 2. Distinguishing Repository, Ref, and Commit

These three concepts must be verified separately:

| Attribute | Meaning | Example | What to Verify |
|---|---|---|---|
| Repository | Where history and code content live | `ORG/APP` | Owner, exact repository, whether it is a fork |
| Ref | Name pointing to a location in the repository | `refs/heads/main`, `refs/tags/v2.4.0` | Which event selected the ref, who can modify the ref |
| Commit SHA | Content identifier of a commit in Git history | Full 40-character hex SHA | Whether actual checkout matches the approved SHA |

A ref is a movable pointer. A commit SHA is a specific content identifier in Git history. For release builds, resolve the ref to a commit SHA and store that SHA in metadata. When reproducing, check out the exact recorded commit instead of re-resolving the branch/tag name later.

You also need to verify the repository. A SHA alone does not indicate which repository it belongs to or whether it is an approved source. The same commit can appear across multiple forks. Build evidence should link repository URI/ID, ref, commit, and workflow/builder identity.

## 3. Understanding Checkout Context by Event

Context variables such as `github.sha` and `github.ref` are determined by the event. Do not assume they always represent the source branch commit a contributor has in mind.

| Event | Common Context | Points to Note |
|---|---|---|
| `push` to branch | `github.sha` is the pushed commit; `github.ref` is the branch ref | Can check out the exact triggering SHA rather than the current branch head |
| `push` tag | `github.sha` is the tagged commit; `github.ref` is the tag ref | Tags can be moved if permissions and policy allow; protect tags and record the resolved SHA |
| `pull_request` | Default checkout typically uses the synthesized merge ref `refs/pull/<number>/merge` | Tests the merge result; if testing the head commit, explicitly select the head SHA |
| `pull_request_target` | Workflow runs in the context of the target repository and base ref | Do not check out and execute untrusted PR code in a job with base repository permissions/secrets |
| `workflow_dispatch` | Ref chosen when the user manually starts the workflow | Check who is permitted to run it, the chosen ref, and the actual commit |
| `schedule` | Typically runs against the default branch | Do not assume history or commit is a release version; record actual branch/commit |
| `workflow_run` | Downstream workflow triggered by another run; its context may be the default branch | Artifacts from the source workflow must be tied to the exact run, repository, head SHA, and treated as untrusted data |

### Pull Request: Merge Commit or Head Commit?

With `pull_request`, GitHub Actions' default checkout typically tests the synthesized merge commit between the base branch and the contributor branch. This answers: how will the change behave when integrated into the current base branch?

If the goal is to test solely the contributor branch's content, the workflow can check out `github.event.pull_request.head.sha`. In that case, record that this is the head commit and understand the result does not represent the merge result. When pulling code from a fork, identify the repository containing the head commit; do not assume the SHA exists in the base repository.

The two options have different goals:

- **Merge ref:** tests the expected integrated state with the base branch.
- **Head SHA:** tests the contributor branch commit independently.

Do not use the result of one option to claim the other has been verified. For PR jobs, always treat source code as untrusted: do not provide production secrets, do not grant write or OIDC permissions unless required, and do not run on privileged runners.

## 4. Selecting Immutable Refs for Release Builds

Branches like `main` and tags like `v2.4.0` are human-friendly reference names, but they can change. Release builds should resolve those names to a specific SHA and keep the SHA as the input for subsequent steps.

Principles:

- Use the commit SHA from a verified event as the `ref` for checkout.
- For release tags, verify the tag was created from a reviewed commit, protect tag create/move/delete permissions, and record the commit SHA the tag points to.
- Do not re-resolve `main` in a later job and assume it is still the commit tested in an earlier job.
- Do not use `latest`, branch names, or mutable tags as the sole identifier of an artifact.
- If multiple jobs need the same source, pass the verified SHA via outputs/metadata and re-verify it in each job.
- If the workflow checks out another repository, declare the repository explicitly and verify owner/ID along with commit.

An artifact can be built from commit A, while by the time the publish job runs later, `main` has advanced to commit B. If the publish job checks out `main` again, it could package B while earlier test/provenance reports belong to A. Keeping one immutable SHA across the workflow prevents this drift.

## 5. Example: Checking Out the Exact Push Event Commit

The following example is for a build workflow triggered on push to `main`. The checkout action is pinned to a full reviewed commit SHA; placeholders must be replaced with actual SHAs before use.

```yaml
name: build

on:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  build:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout event commit
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.sha }}
          fetch-depth: 1
          persist-credentials: false

      - name: Verify checked out source
        shell: bash
        run: |
          expected="$GITHUB_SHA"
          actual="$(git rev-parse HEAD)"
          test "$actual" = "$expected"
          printf 'SOURCE_SHA=%s\n' "$actual"

      - name: Build
        run: ./ci/build.sh
```

The verification step compares the checked-out commit against the event SHA. If the two values differ, the job stops before building. `persist-credentials: false` prevents credentials configured by checkout from remaining in the workspace Git config after fetching code. `fetch-depth: 1` is sufficient for simple SHA verification; if tag ancestry, changelog, or merge-base is needed, fetch the required history and still verify `HEAD`.

Do not simply print the SHA and continue on mismatch. The comparison must be a mandatory condition that exits non-zero when mismatched. In real workflows, record repository URI/ID, ref, and SHA in build metadata alongside the workflow run ID.

## 6. Intentionally Checking Out a Pull Request Head Commit

If the goal is to test the pull request's head commit, you can specify the SHA in the event payload. Minimal example:

```yaml
name: pull-request-check

on:
  pull_request:

permissions:
  contents: read

jobs:
  test-head:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout pull request head
        uses: actions/checkout@<40_HEX_COMMIT_SHA>
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          fetch-depth: 1
          persist-credentials: false

      - name: Verify head commit
        shell: bash
        run: |
          expected="${{ github.event.pull_request.head.sha }}"
          actual="$(git rev-parse HEAD)"
          test "$actual" = "$expected"

      - name: Run unprivileged tests
        run: ./ci/test.sh
```

This is an example of selecting the head SHA; when the head commit comes from a fork, the checkout action must be able to fetch the commit from the repository containing it. If configuring `repository` to pull a fork, the repository value from the event must be treated as untrusted input requiring validation, and the job must still run with least privilege. Do not pass secrets or write-scoped credentials to this job.

If the goal is to test the merge result, keep the default `pull_request` checkout or specify the appropriate merge ref, then record the actual merge SHA. Do not label a report "head commit verified" when the job actually tested the merge ref.

## 7. Secondary Sources to Verify

The main repository's commit does not describe all build data if the workflow uses submodules, Git LFS, or downloads additional resources.

**Submodules:** `.gitmodules` specifies the URL and path of the secondary repository; the gitlink commit in the main repository determines the submodule version. Review `.gitmodules` changes, verify host/owner, protocol, and commit of each submodule. Do not allow submodule URLs to point to unapproved external sources. Record the submodule SHA in build metadata.

**Git LFS:** Git commits contain pointer files; large content is downloaded from the LFS server. Verify the LFS endpoint, access permissions, and object hashes. Do not treat the pointer in Git as sole proof that the downloaded object is trustworthy.

**Dependencies and packages:** Use lockfiles, pin versions, and verify integrity/hashes. Record package registries and sources. Checking out the exact commit can still install different dependencies if lockfiles are ignored or the package manager resolves newer versions.

**Container base images:** Pin images by digest instead of mutable tags. Record base image and final image digests. If building inside a container, verify both the toolchain image and the mounted source.

**Externally downloaded scripts:** Do not execute scripts from unpinned URLs. Download from official sources, verify checksums/signatures, and store version/digest. Avoid patterns like downloading the latest script and executing it immediately in a privileged job.

**Generated code and sub-builds:** If a build step generates code or invokes another repository, record inputs, tools, and versions. Do not let a step pull the latest branch from a secondary repository without declaring it in a manifest.

## 8. Avoiding Building the Wrong Source Across Workflows

Certain triggers and multi-workflow patterns easily cause source mismatches:

- **Workflows after `workflow_run`:** the receiving workflow needs to read the source run's metadata and verify repository, workflow name/ID, event, branch, head SHA, and run ID. Only download artifacts tied to the exact verified run. Artifacts from PR/fork runs must be treated as untrusted and not executed in jobs with secrets/OIDC.
- **Workflow dispatch:** record the user-selected ref, check whether the initiator is authorized, and verify the resolved commit. If the release workflow only permits `main` or signed tags, enforce this with policies and environment protections.
- **Tag releases:** verify the tag points to an approved commit. For annotated tags, verify tag signatures if required by the organization; still check the target commit and tag creation permissions.
- **Reusable workflows:** called workflows need to be pinned to a SHA; record revisions of both the caller and reusable workflow. Do not assume the caller repository and reusable workflow repository are the same source.
- **Multi-repository builds:** explicitly declare repository, ref, and SHA for each source. Do not let a job fetch a secondary repository by default branch name.

If one workflow must consume an artifact from another workflow, treat the artifact as untrusted data until run metadata, source commit, digest, and content are verified. Having an artifact uploaded by a workflow in the same organization does not prove it was created from reviewed source.

## 9. Verifying Checkout Before Building

A source verification step can check the following properties:

- Repository remote matches the allowed repository.
- `HEAD` equals the commit SHA selected from the event or release manifest.
- Original ref is recorded; do not infer ref solely from directory names or local branches.
- Working tree is clean before the build, except for changes generated by declared setup steps.
- Submodules are initialized to the exact commits recorded in the main repository.
- Git LFS objects are downloaded properly and hashes are traceable.
- Lockfiles and dependency sources are unmodified after checkout.
- Externally downloaded scripts or binaries are pinned and verified.
- Workflow revision and action/toolchain versions are recorded.

Basic verification command example in Bash:

```bash
set -euo pipefail

EXPECTED_SHA="$EXPECTED_SOURCE_SHA"
ACTUAL_SHA="$(git rev-parse HEAD)"
test "$ACTUAL_SHA" = "$EXPECTED_SHA"

git status --porcelain
git remote -v
git show -s --format='commit=%H%nsubject=%s' HEAD
```

In a real pipeline, set `EXPECTED_SOURCE_SHA` from a value validated in a prior step and fail if the variable is missing or not a valid SHA. `git status --porcelain` should be checked per policy; if checkout or setup intentionally creates files, isolate and record those changes. Do not ignore output just because the build still runs.

If checking the repository remote, do not simply compare strings that may vary in case or aliases. Normalize URLs per organizational conventions and verify owner/repository ID if provided by the platform. A remote URL also does not replace evidence of repository identity if URLs can be redirected or ownership transferred.

## 10. Binding Checked-Out Source to Provenance and Artifacts

Build evidence must point to the exact source that produced the artifact. Useful provenance should contain:

| Field | Value to Record |
|---|---|
| Source repository | Verified repository URI and ID |
| Source ref | Branch/tag/event ref at runtime |
| Source commit | Full SHA checked out and verified |
| Pull request metadata | PR number, head repository/SHA, and merge SHA if applicable |
| Workflow identity | Repository, workflow path, workflow revision, and run ID |
| Builder identity | Platform, runner group/identity, image/toolchain version |
| External inputs | Submodule SHAs, LFS objects, dependency lockfiles, base image digests |
| Artifact | Immutable digest and artifact name |
| Verification | Associated tests, scans, policy gates, and signatures/attestations |

Before publishing or deploying, verify that provenance points to an allowed repository, commit, workflow, and builder. The digest must match the exact artifact downloaded and deployed. If an artifact passes through multiple jobs, do not rebuild another copy and reuse old provenance for the new copy.

For pull requests, provenance needs to distinguish head SHA from merge SHA. If tests run on the merge ref while a release artifact is built from the head commit, clearly record both values and the artifact build rule. Do not merge them into a single ambiguous "source SHA" field.

## 11. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking out `main` instead of event SHA | Build may pull a commit newer than the triggering commit | Check out the specific SHA and verify `HEAD` |
| Using `github.sha` without understanding the event | May pull merge SHA, base SHA, or unexpected context | Document semantics per trigger and record metadata |
| Checking out mutable tag without recording SHA | Later builds may pull a different commit | Protect tags, resolve and store the commit SHA |
| `workflow_run` downloads the latest artifact | May pull an artifact from a different run/repository | Bind artifact to run ID, repository, head SHA, and digest |
| `pull_request_target` checks out PR and runs script | Untrusted code runs in a privileged workflow | Do not execute PR code in a privileged context |
| Not verifying submodules/LFS | Build may use secondary content from the wrong source | Record and verify submodule SHAs and LFS endpoints/objects |
| Rebuilding in the publish job | Artifact differs from the tested artifact | Pass immutable artifacts, verify digest and provenance |
| Checking out secondary repo by default branch | Dependency source can change independently | Declare repository/ref/SHA for every source |

## 12. Checklist Before Accepting a Build

- **Repository:** Are the exact repository/owner and fork origin verified?
- **Trigger:** Which event triggered the workflow? Do ref and SHA match the semantics of that event?
- **Ref:** Which ref does checkout use? Is the ref movable? Has the SHA been resolved and saved?
- **Pull request:** Are head SHA and merge SHA distinguished? Does the job execute untrusted code while receiving secrets/special permissions?
- **Workflow run:** If using `workflow_run`, is the artifact bound to the exact repository, workflow, run ID, and head SHA?
- **Checkout action:** Is the action pinned to a reviewed SHA? Are checkout credentials retained unnecessarily?
- **Secondary sources:** Do submodules, LFS, packages, images, and external scripts have identified sources and digests?
- **Working tree:** Have `HEAD`, remote, and workspace status been checked before the build?
- **Provenance:** Are repository, ref, commit, workflow revision, builder, and artifact digest recorded?
- **Release:** Does the published/deployed artifact match the exact tested and verified digest?
- **Audit:** Can the build source be reproduced and the triggering actor/event traced?

Security gates should halt builds or releases if the repository is outside the allowlist, the checked-out SHA does not match the expected SHA, secondary sources cannot be verified, the artifact is not linked to the inspected run/commit, or provenance lacks required fields. Exceptions need an owner, justification, scope, and expiration date; do not allow jobs to bypass source verification on their own.

## Conclusion

Verifying checkout is the foundational step to proving a build was produced from the exact reviewed code. Verify the repository, understand refs per trigger, check out immutable commit SHAs, distinguish PR head from merge ref, inspect secondary sources, and link artifacts to provenance. When every job uses the same verified source identifier, test results, security gates, and releases can be reliably correlated and audited.
