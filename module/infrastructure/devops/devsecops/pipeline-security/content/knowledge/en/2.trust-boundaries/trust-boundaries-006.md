# Inputs from Branches, Forks, Pull Requests, and External Systems

In the **DEVSECOPS_PIPELINE_SECURITY** module, trust boundaries begin the moment a pipeline receives an event or a code change. Branches, forks, pull requests, release tags, webhooks, and dispatch commands from external systems can all trigger a pipeline run. However, the fact that an event is syntactically valid or accepted by the CI platform does not prove that the code, sender, or accompanying data is trustworthy.

A secure pipeline must determine **who or which system created the input, which repository and ref the input came from, which content will be executed, which permissions are granted to the job, and which conditions permit advancing to a higher-privilege stage**. This is the foundation for protecting the entire CI/CD chain from source code and workflow definitions through runners, secrets, artifacts, and deployment steps.

## Learning Objectives

After this lesson, learners can:

- Distinguish trust levels among internal branches, unprotected branches, forks, pull requests, tags, and events from external systems.
- Identify event fields that must be checked before running code or granting permissions to a job.
- Design workflows that process untrusted code with scoped tokens, isolated runners, and no sensitive secrets.
- Protect webhooks, dispatch commands, and cross-workflow event flows using authentication, scope checks, replay protection, and input controls.
- Bind check results to specific commits and permit release only after inputs, identities, artifacts, and policies are verified.

## 1. A Trigger Event Is Not Proof of Trust

CI/CD is commonly triggered by an event: push, pull request, tag creation, package publication, comment on a merge request, webhook from an issue-tracking system, or workflow run request from another service. An event merely describes what happened from the perspective of the originating platform. The pipeline itself must decide whether that event is authorized to lead to a specific action.

For example, a pull request may come from an internal member or a public fork. Both may be valid and both need checking, yet code in a pull request remains untrusted input until it satisfies the target repository's review process and policies. Similarly, a webhook with a valid signature proves the message was sent by a system holding the corresponding secret; it does not automatically prove the message contents are safe or that the initiator has authority to deploy to production.

Separate three questions:

1. **Event authenticity:** Did the event actually come from an accepted platform or identity?
2. **Content trustworthiness:** Are the code, ref, artifact, and data referenced by the event permitted to be executed or used?
3. **Privilege of the subsequent action:** Do that event and content qualify to receive any tokens, secrets, runners, or deployment rights?

Do not infer the answers to all three questions from a single indicator such as a branch named `main`, a `trusted` label, a sender account, or a passing workflow status.

## 2. Modeling Input Provenance

Before running a job, the pipeline must record and inspect the event context. Field names vary by platform, but key information typically includes:

| Attribute | Meaning | Safe usage |
|---|---|---|
| Event type | Kind of event: push, pull request, release, dispatch, webhook, etc. | Allow only the event types defined for that workflow. |
| Actor / initiator | Person or identity that initiated the event | Check required permissions; never use account name alone as proof of safe code. |
| Source repository | Repository containing the code or input data | Distinguish origin repository from fork; check repository ID against an allowlist. |
| Target repository | Repository receiving the pull request or processing target | Verify this is the repository and project the workflow is intended to serve. |
| Head ref and head SHA | Branch and commit on the source side | Bind check results to a specific SHA; do not trust mutable branch names alone. |
| Base ref and base SHA | Target branch and commit of the change | Verify which branch/milestone the change targets and the corresponding policy. |
| Workflow identity | Workflow, definition version, and calling source | Determine whether the workflow is managed and approved. |
| Approval / environment | Approval and environment the job seeks to access | Grant permissions only after the environment's protection conditions are met. |
| Payload / parameters | Additional data from webhooks, dispatch, or comments | Validate schema, type, size, range, and usage before processing. |

A decision record should preserve the link between event ID, actor, source/target repository, head/base SHA, workflow identity, check results, and permission grants. During incident investigation, these fields identify exactly which input triggered the job and which data the job used.

### Use Immutable Identifiers for Security Decisions

Branch names and tags are mutable references. A branch can receive new commits, be force-pushed, or be deleted and recreated. A tag can be moved if the repository does not lock tags. Therefore:

- Use commit SHAs to identify verified content.
- Bind status checks, reviews, and attestations to the exact SHA they evaluate.
- When verifying protected branch status, query platform policy or use trusted platform-provided claims; do not infer from the branch name string.
- For release tags, restrict permissions to create, modify, and delete tags; verify that the tag points to a commit authorized for release.
- If the ref changes after checking, re-run required checks for the new SHA before merging or deploying.

Using a SHA does not replace reviews or policy. It ensures that check results speak about an exact content state rather than a reference name that could point elsewhere.

## 3. Internal Branches and Protected Branches

Branches in the main repository generally carry higher trust than external forks because branch creation and modification permissions are managed by repository members. However, not all internal branches are equally trustworthy. Experimental branches may contain unreviewed code, contributor accounts can be compromised, and a member with push rights can accidentally introduce dangerous pipeline configurations.

A protected branch is a policy state that must be enforced by the SCM platform. Common controls include:

- Requiring pull requests and reviews before merging into main or release branches.
- Requiring appropriate review counts and CODEOWNERS reviews for workflows, release scripts, IaC, and security config files.
- Dismissing stale approvals on new commits or requiring re-review for sensitive changes.
- Requiring specific status checks bound to the SHA being merged.
- Restricting force-pushes, branch deletions, and policy bypass rights; auditing every bypass.
- Protecting release tags and restricting who can create releases.
- Using a merge queue when changes need re-verification against the latest combined target branch state.

Do not grant production secrets merely because a workflow was triggered from a branch named something like `main`. Grant decisions must rely on SCM-confirmed protection state, an approved workflow, a specific commit, and environment policy.

## 4. Forks and Code from Outside the Repository

A fork is a repository copy controlled by a different owner. The fork creator can modify application code, workflows, build scripts, tests, dependency configs, and files that the pipeline reads. A pull request from a fork is therefore an untrusted input source, even when the submitter is well-intentioned or the diff looks small.

When a workflow runs on a pull request from a fork, malicious code may attempt to:

- Read tokens and environment variables granted to the job.
- Extract secrets from processes, config files, caches, or logs.
- Exfiltrate data over external networks or access internal services visible to the runner.
- Modify test or build scripts to fabricate check results.
- Pollute shared workspaces, caches, or runners to affect subsequent jobs.
- Alter intermediate artifacts or produce outputs that do not match the reviewed code.

Accordingly, jobs checking pull requests from forks need dedicated configuration:

1. Use repository read-only tokens where possible; do not grant write or admin permissions by default.
2. Never provide production secrets, signing keys, cloud credentials, or publish tokens to jobs executing code from forks.
3. Run on isolated runners, preferring ephemeral runners; never share hosts or workspaces with release jobs.
4. Restrict network connectivity and access to internal systems.
5. Control caches across trust levels; never let fork jobs write caches that trusted release jobs use as input.
6. Bind test results to head SHA and base SHA; re-run whenever either commit changes.
7. Transition to privileged jobs only after changes pass review, merge per policy, and the workflow can verify the exact accepted commit.

### Example Read-Only Job Configuration

The example below illustrates declaring least-privilege permissions for a GitHub Actions workflow handling pull requests. Replace the placeholder SHA with an audited full commit SHA and tailor it to actual repository needs:

```yaml
name: Validate pull request

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout pull request revision
        uses: actions/checkout@<FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run validation
        run: ./scripts/validate.sh
```

This example demonstrates several principles: default read-only permissions, checkout without persisting credentials into Git configuration, and a job referencing no secrets. The runner must still be appropriately isolated; `ubuntu-latest` is merely a service runner label and does not by itself prove all risks are mitigated. If the validation script executes code controlled by the pull request, assume that code may behave maliciously.

### Caution with Workflows Running in the Target Repository Context

Some platforms offer event types or triggers that run workflows in the context of the target repository, where base repository tokens and secrets may be available. In GitHub Actions, `pull_request_target` is an example requiring careful understanding: the workflow can receive base repository permissions and read base context. If this workflow checks out and executes code from the pull request head, untrusted code can run inside a privileged job.

Do not use privileged triggers to directly build, run tests, install dependencies, or execute scripts from untrusted pull requests. If automated labeling or commenting is needed, process only validated metadata; do not check out and execute pull request code. Operations needing secrets or write permissions should live in a separate workflow triggered after review and merge conditions have been satisfied.

Reviewing a pull request does not automatically make all workflow commands safe. Reviews must cover changes to workflows, scripts, dependencies, actions, and how jobs receive permissions.

## 5. Pull Requests, Merges, and Merge Queues

A pull request proposes combining changes between a head revision and a base revision. The pipeline must account for both sides. Checking only the head commit without considering the base may produce results that do not reflect the final post-merge state. If the target branch changes while the pull request is pending, conflicts or interactions with new changes can create an untested combination.

A secure workflow typically includes layered checks:

- **When opening or updating a pull request:** run lint, tests, SAST, secret scans, and dependency checks in an isolated environment.
- **Before merging:** verify reviews, CODEOWNERS, status checks, branch protection state, and approval freshness.
- **When the target branch changes:** update or re-check the merge result per repository policy.
- **With merge queues:** run checks on the merge group or combined commit that the queue will push to the target branch; do not treat old head SHA results as sufficient.
- **After merging:** record the actual merge commit or target commit; build artifacts from the accepted revision and bind provenance to that revision.

Status checks must be configured so that an untrusted workflow cannot create a check with the same name as a required check to bypass policy. Repository owners must define accepted check sources, stable job names, and handling rules when check-providing workflows or apps change.

If the pipeline builds artifacts pre-merge for fast feedback, treat those artifacts solely as test outputs. At release time, build or verify artifacts from the merged commit through a trusted release process. Never take an unapproved pull request artifact and promote it straight to production.

## 6. Tags, Releases, and Release Events

Tags and releases often trigger jobs with permission to publish packages, create signatures, or deploy. This is the transition point from code checking to software delivery, so it requires stricter policy than ordinary pushes.

Before allowing a release job to run, verify:

- The tag belongs to an authorized repository and follows release conventions.
- The tag was created by an authorized identity, has not been moved without authorization, and points to a reviewed commit.
- That commit has satisfied mandatory status checks and has no failing or incomplete checks.
- The release workflow is managed, reviewed, and uses pinned actions/toolchains.
- The publish job receives credentials scoped to the target package/repository; the deploy job has separate environment protection and approvals.
- The artifact has a digest, SBOM, signature, and provenance; deployment references the verified digest.

Do not use a tag name like `v1.2.3` alone to prove content. Verify the tag object or commit SHA actually used by the release. If the system allows deleting and recreating tags, audit that operation and re-evaluate any artifacts created from the old tag.

## 7. Inputs from External Systems

Pipelines can receive events from issue trackers, chat platforms, vulnerability scanners, package registries, release systems, orchestrators, or deployment services. Examples include webhooks signaling issue approval, workflow dispatch requests, new package events, scan completion notices, or deploy requests from a release system.

An external system may be an authoritative source for a business event without necessarily having authority to decide every pipeline action. A ticket in "approved" state does not automatically prove the approver is authorized to deploy to production. A new package notification does not prove the package was not tampered with. An authenticated dispatch request still needs bounds on workflow, ref, parameters, and environment.

### Webhook Authentication and Payload Validation

For webhooks, at a minimum:

1. Verify signatures or platform-supported authentication mechanisms using the secret or key belonging to that exact endpoint.
2. Verify event type, sender source, tenant/repository/project, and associated identity against an allowlist.
3. Validate schema, required fields, data types, payload size, and allowed value ranges.
4. Check timestamps, event IDs, or nonces to detect and prevent replay per provider capabilities.
5. Process events idempotently: redelivery of the same event ID must not trigger duplicate deploys or publishes.
6. Pass only necessary fields into the workflow; never turn arbitrary full payloads into commands or privileged environment variables.
7. Log authentication and rejection decisions while stripping secrets and sensitive data from logs.

A valid signature only confirms the message was signed by the key holder. After authentication, still verify actor authority, referenced objects, and requested actions. Never let a webhook freely choose runner names, arbitrary scripts, secrets to read, or shell commands to execute.

### Dispatch, ChatOps, and User-Supplied Parameters

Dispatch and ChatOps commands often take parameters such as branch name, version, environment, or release reason. These fields must be validated against allowlists and policies. For example, environment must be one of the declared values; ref must belong to an authorized repository and branch/tag; package version must match valid formats and be resolved from a trusted source.

Do not concatenate payload data directly into shell commands, workflow expressions, file paths, or secret names. An apparently harmless string can contain control characters, delimiters, expressions, or path traversal sequences. Use parameterized APIs/SDKs, pass data through validated inputs, and apply context-appropriate encoding. When invoking a shell is required, pass an argument array instead of concatenating a command string.

### Cross-Workflow Flows

A workflow triggered by another workflow must verify the identity and origin of the calling workflow. Do not assume an earlier workflow was safe merely because it reported success. If the upstream workflow handled pull requests or artifacts created by untrusted sources, a higher-privilege downstream workflow can become a privilege escalation path.

When passing artifacts between workflows:

- Bind the artifact to the run ID, repository, commit SHA, and workflow identity that produced it.
- Check filename, structure, size, and digest before extracting or using it.
- Avoid extracting archives with paths escaping the workspace or containing dangerous symlinks.
- Never execute scripts or binaries inside an artifact merely because the source workflow succeeded.
- Accept artifacts only from allowlisted workflows/refs/repositories and policy-compliant runs.
- For privileged jobs, re-verify provenance and digest before using the artifact.

In particular, triggers like `workflow_run` or equivalent mechanisms can run in a higher-privilege context than the source workflow. Carefully evaluate artifact origins and prevent data from untrusted workflows from executing in that context.

## 8. Trust Boundaries and Reference Processing Flow

The diagram below illustrates how inputs, checks, and permissions are separated. Pull request checks run in an isolated domain; only once the change is accepted and the revision is clearly identified does the pipeline transition to privileged build/release workflows.

```mermaid
flowchart TD
    EXT["Fork / webhook / dispatch / unprotected branch"] --> EVT["Event intake and source authentication"]
    EVT --> CTX["Inspect actor, repository, ref, SHA, and payload"]
    CTX --> DEC{"Input permitted to process?"}
    DEC -->|No| DENY["Reject, log audit"]
    DEC -->|Yes, untrusted| LOW["Isolated job, read-only token, no secrets"]
    LOW --> TEST["Lint, test, scan, and policy checks"]
    TEST --> REVIEW["Review and branch protection"]
    REVIEW --> MERGE{"Merged per policy?"}
    MERGE -->|No| HOLD["Await review or re-process"]
    MERGE -->|Yes| TRUST["Accepted revision / verified SHA"]
    TRUST --> BUILD["Build on managed runner"]
    BUILD --> PROV["Digest, SBOM, signature, and provenance"]
    PROV --> GATE["Verification and security gates"]
    GATE --> DEPLOY["Approval and per-environment deploy"]
    EVT -.-> AUDIT["Audit events and decisions"]
    TEST -.-> AUDIT
    GATE -.-> AUDIT
    DEPLOY -.-> AUDIT
```

The key point is that trust decisions must be made at each boundary. An input permitted to run checks is not automatically permitted to receive secrets. A reviewed pull request does not automatically mean its artifact can be deployed without building and verifying through the release process. An authenticated webhook does not automatically mean the actor may choose any environment.

## 9. Common Attack Scenarios

| Scenario | Flaw in trust decision | Controls to apply |
|---|---|---|
| Fork submits pull request with token-stealing script | Fork job is granted secrets or write tokens | Read-only job, no secrets, isolated runner, and no shared trusted caches. |
| Pull request edits workflow to run code in privileged context | Trusted workflow checks out and runs pull request head | Do not run head code in privileged triggers; review workflows and separate jobs by privilege level. |
| Release branch is force-pushed after status checks pass | Decision relies on branch name or stale SHA | Branch protection, bind checks to SHA, re-verify actual revision before merge/deploy. |
| Release tag is moved | Tag is treated as an immutable identifier | Restrict tag permissions, verify commit SHA, and audit tag changes. |
| Old webhook is replayed | No check on event ID or timestamp | Replay protection, idempotency, and event validity window. |
| Dispatch payload injects data into shell | Input data is concatenated directly into command | Schema/allowlist validation, safe parameter passing, and avoid shell interpolation. |
| Privileged workflow consumes artifact from untrusted job | Checks only that source workflow succeeded | Verify artifact origin, digest, run identity, archive paths, and provenance; do not execute arbitrary artifacts. |
| Collaborator account is compromised | Actor identity is treated as proof of safe content | Independent reviews, MFA/SSO per policy, branch protection, and per-environment authorization. |
| New package event automatically triggers deploy | Publish event is treated as release approval | Verify package, origin, digest, signature, policy, and separate approval before deploy. |

These scenarios show that authenticating the sender, verifying content, and granting permissions are three distinct steps. Skipping one step can turn the pipeline into a path for untrusted code or data into privileged environments.

## 10. Input-Type Permission Decision Matrix

The matrix below is a starting template. Organizations should adapt it to the sensitivity of the repository, environment, and software being released.

| Input type | Default handling | Appropriate permissions | Conditions to advance to next stage |
|---|---|---|---|
| Pull request from fork | Treat as untrusted code; run checks in isolated environment | Read-only token; no secrets; no deploy/publish rights | Review, merge policy, and re-verification of accepted revision. |
| Pull request from unprotected internal branch | Treat as unaccepted change | Read rights and risk-appropriate isolated runner; no production secrets | Mandatory reviews, status checks, and merge per policy. |
| Push to protected branch | Verify protection state and actual SHA | Appropriate build permissions; publish permissions only in separate job | Commit satisfies policy; artifact and provenance verified. |
| Tag or release | Verify creator, tag rights, and target commit | Narrowly scoped publish rights; deploy requires environment approval | Valid signature, digest, provenance, and release policy. |
| Webhook from integrated system | Verify signature, source, event ID, and payload | Permissions strictly for allowlisted actions | Authorized actor/target and all business conditions satisfied. |
| Dispatch or ChatOps | Authenticate caller and validate every parameter | Permissions constrained by actor, ref, and environment | Additional approval for sensitive actions; complete audit. |
| Artifact from another workflow | Check source, run, SHA, digest, and contents | No default execution; restricted artifact read rights | Provenance and policy verification pass prior to promote/deploy. |

Whenever source, SHA, identity, or permission scope cannot be determined, the pipeline should halt privileged actions and record the reason. Manual fallback handling requires an accountable owner, approval trail, and explicit expiration.

## 11. Testing, Monitoring, and Audit Evidence

To prove that input-handling decisions are sound, the pipeline should retain end-to-end correlated evidence:

- Event ID, event type, timestamp, and originating source.
- Actor or service identity, source repository, and target repository.
- Head/base ref and SHA, merge SHA, or corresponding tag object/commit SHA.
- Workflow identity, workflow version, trigger, and per-job permissions.
- Webhook authentication results, payload validation, allowlist checks, and replay prevention.
- Runner identity, isolation level, token permissions, and list of accessible secrets (without logging secret values).
- Reviews, approvals, status checks, and policy outcomes at decision time.
- Artifact digest, SBOM, signature, provenance, and verification results.
- Decisions to deny, pend approval, merge, publish, or deploy along with approver identity.

Logs must be protected from modification or deletion by the audited job. Do not log raw secrets, webhook signing keys, tokens, or sensitive payloads without explicit justification and protection. Alert on anomalous events such as privileged workflows invoked from unexpected refs, unfamiliar actors requesting deploys, moved release tags, or repeated event IDs.

Regularly test both configurations and runtime behavior: submit a pull request from a fork and confirm the job receives no secrets; alter a SHA and confirm status checks re-run; send an invalid webhook and confirm rejection; replay an event ID and confirm no duplicate execution; test an artifact with a mismatched digest and confirm gate rejection. Perform tests in controlled environments without unnecessary real credentials or production data.

## 12. Checklist Before Allowing Inputs to Trigger the Pipeline

- [ ] Are event type, actor, source/target repository, and authorized workflows identified?
- [ ] Are head/base SHAs or equivalent immutable identifiers recorded, avoiding decisions based solely on branch/tag names?
- [ ] Are release branches, tags, and sensitive workflows protected by reviews, status checks, and restricted bypass rights?
- [ ] Do pull requests from forks or unreviewed code run with read-only tokens, no sensitive secrets, and isolated runners?
- [ ] Do privileged triggers avoid checking out or executing untrusted code from pull requests?
- [ ] Are webhook/dispatch payloads authenticated, schema-validated, value-bounded, replay-protected, and processed idempotently?
- [ ] Is user- or external-system-supplied data prevented from direct concatenation into shells, paths, or privileged expressions?
- [ ] Are artifacts passed between workflows verified for origin, run identity, SHA, digest, structure, and provenance?
- [ ] Do publish/deploy jobs have dedicated identities, tokens, secrets, and per-environment approvals?
- [ ] Does auditing record events, decisions, approvers, and links to artifacts/deployments without leaking secrets?

If an item fails, document the affected input, the permissions it currently holds, potential attack paths, the control owner, and prerequisites before enabling triggers or expanding privileges.

## Conclusion

Branches, forks, pull requests, and external systems are input sources with varying levels of trust. A pipeline must authenticate origins, identify content by SHA or digest, inspect actors and payloads, isolate unaccepted code, bound tokens and secrets, and only then permit transitioning to privileged build, publish, or deploy stages. When every decision is tied to workflow identity, revision, approval, and audit evidence, organizations can trace why an input was permitted to run and why its output qualified to advance through the CI/CD chain.
