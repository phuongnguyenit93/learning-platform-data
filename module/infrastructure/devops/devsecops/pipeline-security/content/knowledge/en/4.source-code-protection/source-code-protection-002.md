# Protecting Branches, Tags, and Release Flow Triggers

Branches and tags are critical references in a source code repository. Branches typically represent development lines or accepted code states; tags usually identify a released version. A push event, tag creation, release creation, or manual run can trigger a pipeline with permissions to build artifacts, publish packages, or deploy. If a user can alter a branch, move a tag, or trigger a privileged workflow without controls, they can introduce unvetted code into the release path.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, protecting branches, tags, and triggers must form a unified control chain: changes are reviewed before entering a release branch; tags are created only from eligible revisions; workflows are triggered only by valid events; and release jobs verify provenance before using write or deployment permissions. A branch named `main`, a `v` prefix, or a "release" status does not by itself prove that the content is safe.

## 1. Roles of branches, tags, and triggers

A **branch** is a movable reference pointing to new commits. Working branches allow parallel development; release or main branches are typically where reviewed changes converge. Because a branch can be updated continuously, pipelines must record the actual commit SHA that was tested and released.

A **tag** is a reference used to mark a specific revision, commonly for versions like `v2.4.1`. Tags can be lightweight or annotated; annotated tags store metadata such as creator, message, and timestamp, and can be cryptographically signed. Tags are not inherently immutable: if repository permissions allow, a tag can be deleted or recreated to point to a different commit.

A **trigger** is an event or action that starts a workflow. Common triggers include:

- Pushing to a branch or creating a tag.
- Opening, updating, approving, or merging a pull request.
- Creating, editing, or publishing a release.
- A user manually starting a workflow.
- One workflow completing and triggering a subsequent workflow.
- An external system sending an event or dispatch request.

These three components are interconnected. Branch policies determine which changes are accepted; tag policies determine which revisions receive a release label; trigger policies determine which events may start work and what permissions a job receives.

## 2. Protecting release branches

Main and release branches must have protection rules managed at the repository or organization level. A branch name is not a security control; rules must be enforced by the source code management platform.

### 2.1. Review and approval requirements

- Require pull requests instead of allowing direct pushes to release branches.
- Define a minimum number of reviewers commensurate with risk; changes to workflows, build scripts, token permissions, and deployment configurations should have a reviewer accountable for security or platform engineering.
- Require code owners (`CODEOWNERS` or an equivalent mechanism) to review sensitive paths such as workflow directories, build scripts, Dockerfiles, deployment manifests, and policies.
- Invalidate stale approvals when commits change after review, if supported by the platform.
- Require review threads to be resolved and document justifications for any exceptions.
- Restrict who can bypass reviews or branch protections; bypass rights must be granted separately, monitored, and periodically reviewed.

Reviews must evaluate both application code and changes that can alter pipeline behavior. A pull request modifying just a few lines of YAML can expand token permissions, switch runners, alter triggers, or expose secrets to a job.

### 2.2. Enforcing automated checks

Required status checks should include checks appropriate to the repository's risk profile, for example:

- Unit tests, integration tests, and builds.
- SAST, secret scanning, and configuration checks.
- Dependency review, package vulnerability scanning, and container scanning.
- Checks for IaC, deployment policies, and workflows.
- Signature or integrity verification for critical inputs.

Accept only check results bound to the exact commit being merged. Configure stable check names and specify the trusted app or system publishing the results when the platform supports it. Prevent situations where an untrusted workflow can create a check with the same name to satisfy protection requirements. For frequently updated branches, consider requiring the branch to be up to date with the base branch or using a merge queue to test the final merged state.

Do not enable excessive checks without owners. Each required check must have an accountable owner, a clear purpose, and a failure-handling procedure. If a check is disabled, renamed, or waived, that change must also be controlled.

### 2.3. Restricting push and branch deletion rights

Restrict which users or bots are allowed to push directly to release branches. If exceptions exist for service accounts, grant only necessary permissions and use dedicated identities. Prevent deletion of main branches, force-pushes, or history rewrites on branches where integrity must be preserved. Administrative privileges can override certain rules depending on the platform, so both admin permissions and audit logs of bypass actions must be controlled.

For maintenance or release branches, clearly define their lifespan, owners, and criteria for receiving patches. Do not leave multiple legacy release branches open to changes without equivalent review policies.

## 3. Protecting tags and version identifiers

Release tags are often the starting point for packaging or publishing. If a tag can be moved after an artifact is released, the same version identifier can point to different contents at different times. This undermines traceability and can cause users to download the wrong artifact.

### 3.1. Controlling who can create, modify, or delete tags

- Use rulesets or tag protections to restrict who can create tags matching release patterns, such as `v*`.
- Restrict tag deletion and prohibit or strictly control moving already-released tags.
- Separate permission to create release tags from routine code write permissions if the workflow requires it.
- Use a dedicated release account or bot with narrow permissions and audit logging.
- Define versioning conventions, such as Semantic Versioning, prefixes, and prerelease handling.
- If the platform supports immutable releases or immutable tags, enable appropriate policies after assessing operational impact.

Do not treat a release tag as a label that can be arbitrarily updated to "fix" a release. If a patch must be released, create a new version tag and record its relationship to the previous version.

### 3.2. Verifying tags point to eligible commits

Before releasing, verify:

1. Does the tag match the expected pattern and valid version format?
2. Does the tag point to a verified commit SHA recorded in the logs?
3. Is the commit in the history of a protected release branch, or does it have equivalent approval evidence?
4. Did all required checks and reviews pass on that exact commit?
5. Does the tag carry a valid signature if signing is required by policy?
6. Has the tag ever been used for another artifact? If so, does duplicate handling prevent silent replacement?

Signed annotated tags help verify the identity of the user or system that created the tag and detect tampering with tag metadata. However, a valid signature does not prove that the tagged commit was reviewed or passed security gates. You must verify the signer, target commit, origin, and release policy.

### 3.3. Avoiding confusion between tags and artifacts

A tag identifies a source revision; an artifact digest identifies the exact contents of a built package. The same tag can produce different artifacts if dependencies, builders, or build parameters change. Therefore, release records should link the tag, commit SHA, workflow revision, builder identity, input dependencies, artifact digest, and provenance. After release, promote the exact same digest across environments rather than rebuilding based solely on the tag name.

## 4. Controlling release flow trigger points

Each trigger has different trust characteristics and privileges. Inventory allowed triggers, who can generate events, which workflows run, and what permissions workflows receive.

| Trigger | Primary risk | Recommended controls |
|---|---|---|
| Push to main branch | Changes to the branch or workflow can trigger builds/deployments | Branch protection, required checks, push restrictions, and job conditions |
| Tag push | A tag may point to an unapproved commit or be moved | Tag rulesets, commit verification, signatures if needed, and immutable releases |
| Pull request | Unvetted code may be executed | Minimal read-only permissions, isolated runners, no release secrets |
| Release event | A release may be created or edited manually, not necessarily matching a verified artifact | Verify tag, digest, provenance, and creator permissions |
| Workflow dispatch | The initiator may select an inappropriate branch, input, or environment | Restrict actors, validate inputs, protect environments, and verify revision |
| Workflow run | A downstream workflow may erroneously trust artifacts or data from an untrusted workflow | Verify source workflow, commit, artifact digest, and download permissions |
| Repository/external dispatch | External systems may send data or trigger requests | Authenticate sender, validate schema, prevent replays, and limit permissions |

### 4.1. Push trigger

Pushing to a release branch is typically appropriate for running CI after changes are merged. However, a workflow that merely filters `branches: [main]` does not replace branch protection. If a user can push directly or modify the workflow, the trigger can still run on unreviewed code.

Jobs with publish or deploy permissions should check branch and event conditions at the job level, while using environment protections and dedicated identities. Do not grant write permissions at the workflow level if only one job requires them.

### 4.2. Tag trigger

Tag triggers are commonly used to start release processes. A `v*` pattern only filters the tag name; it does not verify that the tag was created by an authorized actor or points to a valid commit. The release job must verify the tag and commit against policy before publishing. If verification logic is stored in the untrusted revision the tag points to, ensure the verification step is loaded from a protected workflow/policy source pinned to a trusted revision.

### 4.3. Release event

A release on a source code platform can be created manually or by a bot. Verify that the release is bound to an allowed tag, the tag points to a reviewed commit, attached artifacts have explicit digests, and the actor is authorized to create releases. Editing release notes may be benign, but changing tags or replacing assets affects integrity and must be audited.

### 4.4. Manual triggers

Workflow dispatch is useful for approved deployments, rollbacks, or operational tasks. Manual inputs must be treated as untrusted data: validate types, value ranges, environment names, and artifact digests. Do not accept arbitrary script paths or shell commands as inputs. Restrict which actors can trigger the workflow and require environment approvals for production actions.

If users can select a branch when starting a run, verify the actual branch and commit being executed. Never assume the initiator picked the right branch or tag merely because the UI presents a dropdown list.

### 4.5. Triggers from other workflows or external systems

With `workflow_run` or equivalent mechanisms, the target workflow must verify the source workflow, repository, event, branch, commit, and artifacts. Exercise particular caution when the source workflow can run on untrusted pull requests. Artifacts or caches from a source workflow are input data, not trust evidence.

With `repository_dispatch` or webhooks, authenticate the sender, verify webhook signatures or credentials, restrict event types, and validate payloads. Add nonces or expiration windows to reduce replay risks. Payloads must never be turned directly into shell commands, privileged filenames, or unvalidated deployment parameters.

## 5. Designing workflow triggers with least privilege

The example below illustrates separating pull request testing, main branch CI, and release tag triggers in GitHub Actions. This is an event-filtering configuration, not a complete release verification mechanism.

~~~yaml
name: source-and-release-events

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags:
      - 'v*'

# Default permissions are read-only for the repository.
permissions:
  contents: read

jobs:
  pull-request-checks:
    if: github.event_name == 'pull_request'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout proposed code
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run tests without release credentials
        run: ./ci/test.sh

  branch-ci:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout protected branch
        uses: actions/checkout@<reviewed-full-commit-SHA>
        with:
          persist-credentials: false
      - name: Run trusted branch checks
        run: ./ci/branch-checks.sh

  release-validation:
    if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Validate release tag and target commit
        uses: organization/security-actions/verify-release-ref@<reviewed-full-commit-SHA>
        with:
          protected-branch: main
~~~

In real-world systems, keep in mind:

- Pull requests may still execute contributor-controlled code; runners must be isolated and jobs must have no release secrets.
- `branches` and `tags` are event filters. They do not replace branch rulesets, tag protections, or actor permission checks.
- The release validation step uses an action managed by the security team and pinned to a full commit SHA. Verification logic must come from a protected source; do not execute scripts checked out from the tag's revision before validating the tag and commit.
- Publish jobs need separate package/release write permissions; deploy jobs need dedicated OIDC identities and environment protections.
- Do not grant a workflow write or deploy permissions simply because that workflow also handles pull requests.

## 6. Verifying commits and provenance before release

Before publishing, a release gate must link the following identifiers:

| Evidence | Meaning | Verification |
|---|---|---|
| Tag and tag object | Version name and tag creation metadata | Pattern, creator, signature, and tag state |
| Commit SHA | Source revision being released | Is the commit on an eligible branch and did all checks pass? |
| Workflow revision | Process definition that built the artifact | Did the workflow come from a protected and authorized source? |
| Builder identity | System or workload that produced the artifact | Is the identity trusted by policy? |
| Artifact digest | Exact contents of the artifact | Does the digest match the tested and approved artifact? |
| Provenance/attestation | Evidence of source, builder, and build process | Are signatures, subjects, sources, and required attributes valid? |

Never rely solely on filenames, release names, or tags as evidence. Names can collide or be changed; digests and provenance verify exact contents. If tags are signed, verify the public key or signer identity against a managed trust store, and check revocation status and expiration per policy.

## 7. Exception processes and emergency changes

Hotfixes or emergency deployments are sometimes necessary. An exception process must be defined in advance rather than disabling all branch protections under time pressure.

- Define who is authorized to approve exceptions and under what conditions they may be used.
- Record the reason, scope, commit, tag, environment, and expiration of the exception.
- Require post-deployment follow-up reviews if full review could not be completed beforehand.
- Retain audit logs of bypass actions, tag creations, release edits, and deployments.
- Revoke exception privileges upon expiration and re-verify policy compliance.
- Never allow exceptions to skip baseline controls such as commit identification, artifact verification, and deployment identity checks.

If an emergency tag must be created, the tag must still point to an identified commit and leave an audit trail. If sufficient evidence to verify provenance is unavailable, limit the target environments and release scope according to a documented risk governance decision.

## 8. Auditing and monitoring branch, tag, and trigger changes

Audit logs must be able to answer who changed protection rules, who pushed or merged, who created/deleted tags, which workflows were triggered, and which artifacts were published or deployed.

Events to monitor:

- Adding, editing, or deleting branch rulesets, tag rulesets, and required status checks.
- Changes to `CODEOWNERS`, bypass rights, admin privileges, or push-authorized user lists.
- Force-pushes, branch deletions, and creating/deleting/moving release tags.
- Creating, editing, or deleting releases and attached assets.
- Changes to triggers, workflow permissions, environment protections, secret references, or OIDC trust policies.
- Manual workflow runs, including initiator, inputs, branch, and actual commit executed.
- Verification results for tags, signatures, provenance, artifact digests, and deployments.

Send logs to a centralized system with dedicated write access, protected from modification by the monitored pipelines and synchronized in time. Alert on out-of-process branch/tag protection changes, deleted or moved release tags, privileged workflows triggered from unusual sources, or releases created without check evidence.

## 9. Checklist for protecting branches, tags, and triggers

- [ ] Main and release branches have rulesets or branch protection enabled.
- [ ] Merges require pull requests, appropriate reviews, and required checks bound to the exact commit.
- [ ] Changes to workflows, build scripts, token permissions, and deployment manifests have code owner reviews.
- [ ] Direct pushes, force-pushes, branch deletions, and bypass rights are restricted.
- [ ] Release tags follow clear patterns and creation/deletion permissions are controlled.
- [ ] Released tags cannot be silently moved; immutable policies are enabled where supported by the platform.
- [ ] Tags are verified to point to eligible commits; signatures are checked when required by policy.
- [ ] Pull request triggers do not provide secrets or publish/deploy permissions.
- [ ] Tag and release triggers verify the actor, tag, commit, workflow, and artifact.
- [ ] Workflow dispatch checks the actor, inputs, branch, commit, and environment.
- [ ] Workflow runs and webhooks verify source, payload, and artifacts before use.
- [ ] Publish and deploy jobs use dedicated permissions, separate identities, and per-environment approvals.
- [ ] Audit logs record policy changes, tag operations, triggers, releases, and deployments.

## Conclusion

Protecting branches, tags, and triggers controls who can introduce code into the release path and under what conditions pipelines can exercise sensitive privileges. Branches require reviews and mandatory checks; tags must be managed as version identifiers that could otherwise be altered; triggers must clearly separate unvetted code from release flows. When these policies are linked with commit SHAs, artifact digests, provenance, job identities, and audit logs, teams can trace and verify every release from initial change to target environment.
