# Distinguishing the pipeline configuration branch from the checked-out code branch

In CI/CD, the workflow defines how a job is triggered and executed; the checkout step determines which source code is brought into the workspace for building or testing. These two contents can come from different revisions. If a team only looks at the checked-out branch without identifying where the workflow came from, or assumes that because the workflow is trusted every script in the workspace is also trusted, the pipeline may execute unvetted code in a high-privilege context.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, at least three identifiers must be tracked separately: the revision containing the workflow definition, the revision containing the checked-out source code, and the revision of external actions or tools. The triggering event determines how the platform selects the workflow; the checkout configuration determines what enters the workspace; job permissions determine what that content can do. Separating these factors helps secure pull requests, reusable workflows, releases, and deployment jobs.

## 1. Distinguishing three types of revisions

A pipeline can use multiple code sources simultaneously:

| Revision type | Role | Questions to answer |
|---|---|---|
| Workflow revision | Contains trigger definitions, jobs, runners, permissions, and steps | From which commit or branch did the platform load the workflow? Who can change that revision? |
| Checkout revision | Contains application code, tests, build scripts, and configs processed in the workspace | Which branch, merge commit, or commit SHA is the job checking out? |
| Action/tool revision | Contains actions, plugins, scripts, or tools executed outside the workspace | From which repository/registry does this component originate, and to which version is it pinned? |

The three revisions can coincide, but this should not be assumed. For example, a workflow selected from the default branch can check out a pull request commit. A release workflow can call an action from a dedicated security repository. An artifact verification job can use a validator pinned at an independent commit to inspect an artifact produced by a build job.

Every execution should store these identifiers alongside the event, repository, job ID, and artifact digest. When an incident occurs, this information allows determining which orchestration logic ran, which code executed, and which tools participated.

## 2. Why the workflow branch and checkout branch can differ

The workflow engine selects the workflow definition according to each event's rules. After the workflow is loaded, a checkout step can retrieve code from another revision by specifying a ref or SHA. This is useful when testing pull requests, building a specific commit, or pulling governance scripts from another repository.

Examples:

- The workflow is loaded from the revision selected by the platform for a pull request event.
- A checkout step fetches the merge commit to test the expected merge outcome.
- Another step checks out the contributor's head commit to inspect the exact proposed changes.
- A validator is fetched from a security repository at a pinned commit to evaluate an artifact.

Keep in mind that checkout does not alter the source of the already-loaded workflow. Likewise, loading a workflow from a protected branch does not make code in the workspace trustworthy if the checkout step fetches a revision from a pull request or external source.

~~~mermaid
flowchart TD
    A["Event: pull request / push / dispatch"] --> B["CI platform selects workflow revision"]
    B --> C["Workflow defines permissions and jobs"]
    C --> D["Checkout selects source revision"]
    C --> E["Action/tool uses its own revision"]
    D --> F["Workspace: app, tests and scripts"]
    E --> G["External execution logic"]
    F --> H["Job executes with assigned privileges"]
    G --> H
    H --> I["Logs, cache, artifact and network"]
~~~

## 3. How events affect workflow revision

Workflow selection details depend on the CI/CD platform and event type. For GitHub Actions, distinguish the following cases:

| Event | Workflow and ref context | Points of attention |
|---|---|---|
| `push` | Workflow is evaluated against the pushed revision; ref points to the triggering branch or tag | Record the SHA of the pushed commit; do not save only the branch name |
| `pull_request` | Workflow runs in pull request context; default ref and SHA typically represent the merge ref/merge commit | Pull request code can affect checked-out content and build files; clarify whether checking merge result or head commit |
| `pull_request_target` | Workflow runs in the context of the target repository's default branch | May have target repository permissions and secrets; never run code from the pull request head in a privileged job |
| `workflow_dispatch` | Workflow must exist on the default branch to receive the event; initiator can choose the ref to run | Distinguish the chosen ref from the managed workflow source; verify actor, ref, and actual commit |
| `workflow_run` | Observing workflow triggers after another workflow completes | Target workflow may hold elevated privileges; artifacts from source workflow must be treated as untrusted input until verified |

Do not generalize one platform's details to all CI providers. For GitLab CI, Azure Pipelines, Jenkins, or self-hosted systems, determine specifically how the platform picks pipeline files, includes templates, and checks out sources. Regardless of platform, the questions remain identical: which revision did the workflow definition come from, which revision does checkout fetch, and what permissions are granted to executed code?

## 4. Distinguishing pull request merge commits from head commits

When checking pull requests, there are two common goals:

**Checking the head commit:** verifies changes authored by the contributor. This is the specific revision of the source branch. It is useful when wanting to inspect the exact content submitted by the contributor.

**Checking the merge commit:** verifies the result when the source branch is merged with the current target branch. It helps catch conflicts or bugs that only appear when the two branches combine.

These two goals are not equivalent. The merge commit can change as the target branch updates; the head commit may not reflect the final post-merge outcome. CI must record which revision type was checked and ensure required status checks bind to the commit matching merge rules.

GitHub Actions example:

~~~yaml
steps:
  - name: Checkout pull request head for source checks
    uses: actions/checkout@<reviewed-full-commit-SHA>
    with:
      ref: ${{ github.event.pull_request.head.sha }}
      persist-credentials: false
~~~

This example checks out the pull request head commit. If the goal is to test the merge result, use the default ref of the pull request event or specify the merge ref per platform documentation. Never confuse the two results or attach check outcomes from one revision to another.

When a pull request comes from a fork, the head commit is controlled by the contributor. Jobs running this revision must be treated as running unvetted code, even when the workflow file was selected from the target repository via platform-specific mechanics.

## 5. Risks when checking out pull request code in privileged workflows

A workflow may be managed on the default or protected branch yet still check out pull request code and run contributor scripts. If the job has secrets, write tokens, OIDC permissions, or internal network access, that code can utilize those privileges.

Common abuse vectors:

- Test scripts reading environment variables or config files containing secrets.
- Package lifecycle hooks executing during dependency installation and reading job credentials.
- Makefiles or Dockerfiles executing extra commands during builds.
- Local actions loaded from the workspace executing pull-request-supplied code.
- Scripts obtaining workload tokens or calling APIs using the job's assigned identity.
- Malicious code writing data into artifacts, caches, or logs for later use by privileged jobs.

Specifically, GitHub Actions provides the **pull_request_target** event for tasks requiring target repository context, such as labeling or commenting. Workflows for this event run from the default branch and can receive target repository permissions/secrets. If the workflow checks out the pull request head and executes scripts, tests, or actions from there, untrusted code can run in a privileged context.

Principles:

- Use `pull_request_target` for required metadata operations; do not let it execute contributor code.
- If pull request code testing is needed, use a `pull_request` workflow with least privilege and isolated runners.
- Do not pass release secrets or cloud credentials into jobs running unvetted code.
- Do not consume artifacts or caches created by untrusted jobs inside privileged jobs without verification.

## 6. Designing explicit checkouts

Every checkout step needs a clear purpose. When default checkout behavior is insufficiently explicit, specify the exact ref and record the actual commit SHA.

### 6.1. Checking out source for testing

For pull requests, explicitly pick either the head commit or merge ref depending on check goals. When using the head commit, extract the SHA from the event payload rather than using a branch name controlled by the submitter. When using the merge ref, record the SHA of the merge commit generated by the platform.

Do not check out an arbitrary branch supplied via inputs and run with secrets. Inputs must be validated, and job permissions must match the trust level of the selected revision.

### 6.2. Checking out scripts or policies from managed sources

If a job needs control scripts independent of the source code, place scripts in a separate security or managed action repository. Pin revisions using full commit SHAs, review changes, and grant minimal read access.

~~~yaml
steps:
  - name: Checkout application source
    uses: actions/checkout@<reviewed-full-commit-SHA>
    with:
      ref: ${{ github.sha }}
      path: app
      persist-credentials: false

  - name: Checkout trusted policy tools
    uses: actions/checkout@<reviewed-full-commit-SHA>
    with:
      repository: organization/pipeline-policy
      ref: <trusted-policy-commit-SHA>
      path: policy
      persist-credentials: false

  - name: Validate source using trusted policy
    run: ./policy/bin/validate-source.sh ./app
~~~

This is an illustrative structure. The policy repository, SHAs, and scripts must be replaced with approved sources. The validator must treat source code as data and never source or evaluate scripts from the `app` directory. If the validator must parse complex formats, run it in a sandbox with minimal read permissions.

### 6.3. Do not rely on branch names for verification

Branch names can change or be reused. When sensitive actions occur, verify:

- Exact repository.
- Triggering event and actor.
- Selected ref.
- Actual commit SHA after checkout.
- Relationship of the commit to protected branches.
- Workflow revision and action/tool revisions.

If a branch moves while the workflow runs, the checked-out commit SHA still identifies the actual content. Therefore, record the SHA rather than just the branch name.

## 7. Reusable workflows and actions have independent revision sources

Reusable workflows and actions can come from other repositories. They are part of the execution chain and must be managed as dependencies capable of affecting pipeline privileges.

- Pin reusable workflows and third-party actions by full commit SHA where supported by the platform.
- Review called workflows and the inputs/secrets they receive.
- Limit permissions passed to reusable workflows; do not grant broader rights than the caller needs.
- Do not pass secrets into a reusable workflow merely because it declares secret inputs.
- Record reusable workflow/action revisions in build metadata or audit records.
- Update SHAs through deliberate review, testing, and release processes.

A reusable workflow may be pinned at a trusted revision, yet if it checks out code from a caller-selected branch and executes scripts therein, those scripts still carry the trust level of the checked-out source. Pinning the workflow does not replace controlling the source revision.

## 8. Passing artifacts between workflows of differing trust levels

A common pattern is a pull request workflow running tests and creating temporary artifacts, followed by a downstream workflow running post-merge or post-approval to release. When transferring artifacts between workflows, do not assume an artifact is safe simply because it was uploaded by a successful run.

Consuming workflows must verify:

1. Do the source repository and workflow match allowed sources?
2. Which event triggered the source workflow?
3. Which commit SHA is the artifact bound to, and is that revision permitted?
4. Does the artifact digest match the verified digest?
5. Do provenance or attestations confirm a valid builder and workflow?
6. Is the artifact treated as data, or executed prior to verification?

With GitHub Actions, `workflow_run` can run in a context holding repository permissions and secrets even though the prior workflow handled a pull request. Consequently, the target workflow must verify the source run and artifact, and avoid executing scripts or binaries retrieved from unvetted artifacts. Where possible, build artifacts from merged commits using trusted builders and promote the exact same digest across environments.

## 9. Example workflow model with distinct boundaries

The following example illustrates two flows: secretless pull request testing and source checks on a protected branch. Actual configurations require branch protection, required checks, runner isolation, and release policies.

~~~yaml
name: source-validation

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  pr-test:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed head
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          ref: ${{ github.event.pull_request.head.sha }}
          persist-credentials: false
      - name: Run untrusted source tests
        run: ./ci/test.sh

  protected-branch-check:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout pushed commit
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          ref: ${{ github.sha }}
          persist-credentials: false
      - name: Run branch validation
        run: ./ci/branch-validation.sh
~~~

Items to verify:

- The `pr-test` job executes contributor-proposed code. It must not receive secrets or write permissions and needs an isolated runner.
- The `protected-branch-check` job runs commits pushed to `main`; this condition is only safe when branch protection and push permissions are properly configured.
- Both jobs check out explicit revisions and disable Git credential persistence if authentication is not needed post-checkout.
- If workflow definitions can change in pull requests, protect workflows via reviews and repository policies. Do not assume that because `main` is protected, workflows across all events originate from `main`.
- Publish or deploy tasks should reside in separate jobs, verify artifacts and provenance, and use dedicated identities and environment protections.

## 10. Auditing differences between workflow revision and checkout revision

When investigating a build or release, recording only the source commit is insufficient. Audit records should store:

- Repository and triggering event.
- Initiating actor or system identity.
- Workflow path, workflow revision, or run info enabling identification of the loaded workflow.
- Ref and SHA of source checkouts in each job.
- Ref/SHA of key actions, reusable workflows, plugins, and tools.
- Runner image/version, job ID, and granted permissions.
- Artifact digest, provenance, security gate outcomes, and related deployments.

Monitor for anomalous signs:

- Workflows running from unapproved revisions.
- Release jobs checking out branches or SHAs other than the reviewed commit.
- Privileged workflows checking out pull request heads.
- Actions or reusable workflows having SHAs altered out-of-process.
- Artifacts from untrusted workflows being downloaded or executed by high-privilege jobs.
- Changes to workflow triggers or checkout refs immediately prior to a release.

Logs should be sent to a centralized system with dedicated write permissions and synchronized clocks. Do not log raw secrets; record identifying metadata and access outcomes.

## 11. Pre-execution job checklist

- [ ] Identified the workflow revision used by the platform for the event.
- [ ] Identified the source repository, ref, and actual checked-out commit SHA.
- [ ] Identified relevant action, reusable workflow, and tool revisions.
- [ ] Clearly distinguished head commit checks from merge commit checks.
- [ ] Pull request or external source code is treated as unvetted.
- [ ] Jobs running unvetted code hold no release secrets or write/deploy rights.
- [ ] Pull request code is not checked out and executed in privileged workflows like `pull_request_target`.
- [ ] Scripts/policies used for privileged decisions come from managed sources and pinned revisions.
- [ ] Cross-workflow artifacts are verified for source, commit, digest, and provenance before use.
- [ ] Runners and networks are isolated according to source trust level.
- [ ] Audit logs record workflow revision, checkout SHA, action revision, actor, and job ID.

## Conclusion

The workflow branch and the checked-out branch answer two different questions: which logic orchestrates the pipeline, and which code does the job actually process. Triggers can cause the platform to load a workflow from one revision while checkout pulls source from another; actions and reusable workflows also carry independent revision sources. Pipeline security requires recording and verifying each source, distinguishing head commits from merge commits, never executing unvetted code in privileged jobs, and consuming artifacts only after verifying provenance. When revisions and permissions are correlated in audit records, teams can trace accurately from event to executed code and released artifacts.
