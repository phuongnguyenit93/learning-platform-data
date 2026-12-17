# What gets executed and which identity is granted per event

A CI/CD pipeline can be triggered by pull requests, pushes, release tags, schedules, manual actions, or webhooks from external systems. Each event carries a different context: who requested the run, which source code is inspected, which workflow definition is used, and what permissions the job may receive. If a pipeline only checks that a workflow succeeded without accurately identifying the event context, it can execute untrusted code under a high-privilege identity.

Secure design must separate three questions. **Which event triggered the pipeline?** **Which code and workflow definition will be executed?** **Which identity is granted to each job, and what is that identity permitted to do?** Answers to the latter two questions cannot be inferred solely from the event name or the account that clicked run. Policies must bind the event to the code source, workflow revision, job permissions, secrets, and target environment.

## 1. Events are inputs to security decisions

Triggers determine when a pipeline starts. Event payloads typically contain data such as repository, ref, commit SHA, branch name, pull request author, commit contents, tags, release metadata, or webhook parameters. Portions of this data are controlled by users, contributors, or external systems. Therefore, payloads must be treated as inputs requiring verification.

For example, a pull request may come from a public fork and contain code, test scripts, or workflow changes created by an external contributor. A push to a protected branch has generally passed repository review processes, yet the exact commit and workflow still need verification. A manual run may be requested by an authorized operator, yet their entered inputs still require validation and production deployment permissions must be controlled separately.

Do not conflate the following concepts:

- **Event:** the event type and payload that triggered the pipeline.
- **Actor:** the user or application that generated the event or requested the operation.
- **Source revision:** the commit/ref that the job actually checks out and processes.
- **Workflow revision:** the pipeline definition version being executed.
- **Job identity:** the machine identity or token a job uses to call repositories, registries, clouds, or deployment environments.
- **Approver:** the person or group that approved a protected step.

An actor having repository write access does not mean every piece of code submitted by that actor is trusted. A reviewed commit does not mean the build job is permitted to deploy. A job holding a valid token does not mean that token is permitted to access every resource. Each attribute must be verified against its corresponding policy.

## 2. Classifying events and trust levels

Platforms have their own trigger names and execution rules. The following table outlines high-level evaluation; during implementation, cross-check platform documentation, especially regarding workflow revision, checked-out commit, default token permissions, and secret handling.

| Event type | Inputs to examine | Typically appropriate policy |
|---|---|---|
| Pull request from fork or external source | Code, workflow, scripts, branch name, metadata, and artifacts may be externally controlled | Run checks in an isolated environment, minimal read permissions, no release secrets |
| Pull request within the same repository | Author may have write access, but changes are unmerged and may alter workflows | Keep permissions restricted; require review and inspect workflow changes before trusting |
| Push to a protected branch | Commit has passed repository protection conditions | Can run more trusted builds after verifying branch, commit, and workflow revision |
| Push to an unprotected branch | Users with branch write access can alter code or configuration | Restrict permissions; do not grant default release or production access |
| Tag or release | Tag can point to any commit if tag creation rights are uncontrolled | Protect tag rules, verify target commit and creator, require release gates |
| Scheduled run | Trigger usually runs on configuration stored on the default branch or platform-specified revision | Review schedule configuration, restrict secrets, protect against schedule changes, and audit periodically |
| Manual run | Initiator and entered inputs | Verify launch permissions, validate inputs, separate environment approvals for sensitive actions |
| Webhook or external system event | Payload, signature, sender source, timestamp, and replay potential | Verify signature, restrict source, check timestamp/nonce, and verify referenced objects |
| Post-workflow event | Results, artifacts, or metadata from prior workflow | Verify source workflow, run, commit, and artifacts; do not automatically trust source workflow outputs |

Trust level does not depend solely on trigger type. For instance, a push to a protected branch may carry higher trust than a pull request, but if the workflow calls an unpinned action or uses a compromised runner, the pipeline can still be compromised. Conversely, a pull request can be thoroughly tested in a sandbox without granting release permissions.

## 3. Identifying the exact source code and workflow executed

An event may reference multiple revisions: the source branch commit, target commit, temporary merge commit, checked-out commit, and workflow revision. These values are not always identical. For pull requests, platforms may run on the head commit or a merge ref created to simulate merging. Explicitly record which code was checked and which code was used to build the artifact.

Questions to answer for every job:

1. Which repository is the source of the checked-out code?
2. What is the actual commit SHA being built or checked?
3. Is the source ref a branch, tag, or merge ref?
4. From which revision is the workflow loaded, and who can modify that revision?
5. Which actions, plugins, scripts, and images are executed, and at which version or digest?
6. Is the produced artifact bound to the exact commit and workflow revision that passed checks?

Do not use branch or tag names as unique content identifiers. Branches and tags can be moved or updated; commit SHAs and digests identify exact content. When the platform provides event metadata, retrieve it from the platform's authenticated context, then reconcile it against the actual commit in the workspace.

For pull requests, if the goal is to test the expected merge outcome, ensure the tested commit corresponds to the merge result required by policy. If the goal is to test the contributor's content alone, record the head SHA. At release time, artifacts must be built from an approved commit and carry provenance linking to that exact commit. Do not take test reports from one commit and deploy an artifact built from a different commit without corresponding checks.

Workflow revision matters as much as source revision. A pull request can modify workflow files. If the platform executes a workflow definition supplied by the pull request while the job holds secrets or high privileges, a contributor can alter pipeline behavior. Review workflow changes, restrict permissions per trigger, and use appropriate platform protections. For shared workflows, pin immutable revisions so callers know the exact logic executed.

## 4. Actor identity and execution identity are separate concerns

The actor is the user or application that created the event. The execution identity is the credential a job uses when interacting with other systems. These two identities serve different purposes and must not be used interchangeably.

For example, an engineer authorized to create release tags can trigger a workflow. The workflow then runs using a service identity granted permissions to read a registry and deploy to an environment. The actor having tag creation rights does not automatically prove the service identity is only allowed to deploy the artifact for that tag. Systems must bind tokens or OIDC identities to allowed repositories, workflows, refs, and environments.

For each job, determine:

- Actor identity and event source.
- Machine identity or service principal used by the job.
- Resources and operations the machine identity is permitted to access.
- Credential lifetime and revocation conditions.
- How job actions correlate with the actor, run, commit, and artifact in audit logs.

Do not create a single shared administrative account for all jobs. Do not pass tokens from one job to another via artifacts, caches, or outputs. Jobs needing dedicated permissions should obtain credentials from the identity provider based on that job's own identity and conditions.

## 5. Granting permissions by event and by job

Permissions must be scoped at the job level and by purpose. A workflow may contain check, build, artifact signing, and deployment jobs; each job has distinct requirements. If permissions are granted broadly at the workflow level, a job running untrusted code may inherit privileges only needed by release jobs.

| Task | Typically needed least privilege | Permissions to keep out of scope |
|---|---|---|
| Pull request checks | Read code, run tests, post check status | Production secrets, release registry write, deployment |
| Code and dependency scanning | Read code, read lockfiles, submit reports | Repository admin, release artifact write if unneeded |
| Build from protected branch | Read commit, fetch dependencies, write artifacts to scoped build area | Production deployment or unrelated cloud admin |
| Signing or releasing | Read artifacts, request signing via authorized identity, write release registry | Executing arbitrary untrusted content or accessing non-release resources |
| Deployment | Read verified digest, obtain short-lived credential for one environment | Overwriting artifacts, altering policies, or deploying to other environments |

If the platform supports per-job token permissions, declare each permission explicitly. Set defaults as restrictive as possible and expand only in jobs that need them. For cloud permissions, prefer workload identity or OIDC over long-lived access keys. OIDC trust conditions should bind issuer, audience, repository, workflow, ref, or environment per platform capabilities. Do not accept any token from the same organization if only one release workflow is allowed to deploy.

Permissions can depend on events, but do not use an event name alone as the condition for granting all secrets. For example, `push` can occur on an experimental branch or a protected branch. Verify repository, ref, commit, workflow revision, and policy as well. For production deployments, environment conditions and approvals must be evaluated independently.

## 6. Handling pull requests and code from untrusted sources

Pull requests are an essential input because their purpose is proposing changes before merging. Content may include code executed during tests, build scripts, test fixtures, configuration files, or workflow changes. A pull request creator does not need repository write access to introduce such content onto a runner if the repository allows testing fork contributions.

Secure designs should:

- Run pull request jobs on ephemeral runners or isolated environments matching the risk level.
- Grant only required read permissions; do not provide release secrets, cloud tokens, or production credentials.
- Do not execute scripts supplied by pull requests in jobs with registry write or deployment permissions.
- Separately review changes to workflows, build scripts, actions, and runner configurations.
- Restrict network egress and access to internal services when test code does not need them.
- Clean up workspaces, caches, processes, and credentials after the job.
- Treat pull request results strictly as untrusted reports until source and content are verified.

Some platforms provide triggers that run workflows in the target repository context to support tasks like labeling or commenting on pull requests. Mechanisms of this type may use workflows and permissions from the default branch while payloads reference externally submitted code. This is a sensitive boundary: do not check out and execute pull request code in a workflow with secrets or write tokens. If privileged operations on a pull request are needed, separate trusted metadata handling from untrusted code execution, validate payloads, and perform only fixed, bounded operations.

Platform-specific example with GitHub Actions: `pull_request_target` typically runs the workflow in the target repository context and may carry permissions/secrets that `pull_request` from a fork does not. Do not check out and run pull request code in a privileged `pull_request_target` job. This is a platform-specific example; other platforms may have similar mechanisms with different names and rules.

## 7. Pushes, protected branches, and merge events

Pushing to a protected branch is generally an appropriate starting point for a more trusted build pipeline, once the repository enforces required reviews, status checks, bypass restrictions, and workflow protection rules. Even so, verify that the branch is actually protected and the commit was approved. A branch name like `main` does not self-prove that protection policies are enabled or that bypasses are absent.

For pushes to unprotected branches, development tests and builds can run, but release registry write and deployment rights should be restricted. If sharing artifacts is required, use a separate storage area and clearly label the trust level. Do not allow artifacts from experimental branches to be picked up by production jobs purely via easily colliding names or tags.

When using post-merge events or merge queues, identify which commit is checked and which commit lands on the target branch. A merge queue may create a temporary ref or commit to run integration checks. Gates must bind to that exact result, and policies must define how artifacts are rebuilt or promoted after the actual merge.

## 8. Tags, releases, and protecting the release flow

Release tags often signal the start of packaging or deployment. However, a tag is a reference name; if permissions to create, move, or delete tags are uncontrolled, a tag can point to an unintended commit. A tag name like `v2.4.0` is insufficient evidence that code passed review.

To protect the release flow:

1. Enforce tag protection rules or restrict release tag creation to authorized groups.
2. Verify the tag points to a commit merged into a protected branch or satisfying release policy.
3. Record actor, repository, tag, commit SHA, and workflow revision.
4. Build artifacts from the verified commit SHA, rather than re-checking out the tag name later.
5. Generate SBOMs, provenance, and signatures bound to the artifact digest.
6. Require security gates and environment approvals before deployment.
7. Record the actual deployed digest and the approver.

If a tag is deleted and recreated, or a release is edited post-release, establish clear logging and handling policies. Do not automatically trust that every tag prefixed with `v` is a valid release. For repositories with multiple branches or products, allowed tag scopes must be clearly defined.

## 9. Manual runs and user-entered inputs

Manual workflows are useful for controlled releases, maintenance, or re-running tasks. However, initiator permissions and input values are two separate concerns. Someone authorized to launch a workflow can enter environment names, packages, refs, or parameters. Those values still need validation, and sensitive operations require separate approvals or privileges.

Principles:

- Restrict who can launch workflows by repository and environment scope.
- Declare types, default values, and allowlists for inputs; avoid accepting arbitrary shell strings or script paths.
- Verify requested refs and commits; do not let inputs select an unprotected commit for release.
- Do not use inputs as evidence of approval. The initiator does not automatically become a valid approver.
- For production, use environment protection or equivalent approval mechanisms and bind approvals to specific artifact digests.
- Log requester, normalized inputs, commit, artifact, and approver.

Example: a workflow lets operators choose `staging` or `production`. The value `production` only identifies the requested target environment. The system must still check whether the user has permission, whether the commit is valid, whether security gates passed, and whether designated approvers approved.

## 10. Schedules and periodic triggers

Scheduled workflows typically run from configuration stored in the repository or default branch as specified by the platform. This mechanism suits dependency scanning, drift checks, or periodic maintenance. However, if scheduled runs access secrets or internal systems, modifying the workflow can alter the behavior of all future runs.

Protect workflow files and related scripts with mandatory reviews. Scope scheduled job permissions strictly to the objective. If only dependency checks are needed, do not grant deployment permissions. Avoid letting scheduled runs execute content fetched from uncontrolled branches or URLs. For schedules that could overlap, design idempotent operations or concurrency locks so two jobs do not mutate the same resource simultaneously.

Scheduled workflows run without a direct human request. Therefore, logs must show that the trigger was a schedule, which workflow revision was used, and which machine identity executed it. Assign owners to monitor failures and periodically review permissions, secrets, and schedules.

## 11. Webhooks and events from external systems

Webhooks can notify pipelines of releases, security alerts, deployment requests, or changes in external systems. External payloads must not be trusted simply because they arrive from a known URL. Authenticate the sender and protect against spoofing, replay, or payload tampering.

An intake process should:

- Verify the webhook signature using a managed secret or key, with constant-time comparison and the exact algorithm specified by the provider.
- Check timestamps or nonces to reduce replay risk if the protocol supports it.
- Limit payload size, content type, and accepted fields.
- Check referenced repository, project, release, or artifact identifiers against allowlists.
- Do not execute commands or select environments directly from payload strings.
- Forward the request to a least-privilege job; that job re-verifies the target object before acting.
- Store event ID, source, timestamp, verification result, and handling decision.

If a webhook contains only an artifact URL, the pipeline must verify the domain, access rights, digest, and provenance before downloading or using it. Do not download and run content from a URL merely because the webhook signature is valid; a signature authenticates the message, not the safety of referenced content.

## 12. Workflows triggered by other workflows

One workflow can start after another completes. This coordination is useful for check-and-release chains, but a completion event does not self-prove that the prior workflow's outputs are trustworthy. The source workflow may have run on an unprotected branch, been modified, or produced artifacts from untrusted inputs.

The receiving workflow must verify:

- Source repository, workflow ID/revision, and identity.
- Run ID, attempt, event, ref, and commit of the source run.
- Completion status and that mandatory jobs actually passed.
- Artifact ID and digest belonging to that exact run, not merely matching by name.
- Provenance, signatures, and release policy if the artifact enters a higher-trust environment.

Do not use a "workflow completed" trigger to immediately grant secrets or deploy without source verification. Separate reading metadata from executing artifacts. If the source workflow can be controlled by a pull request, the receiving workflow must treat outputs as untrusted data until fully verified.

## 13. OIDC identities and context-based trust conditions

OIDC allows jobs to obtain an identity token from the CI platform and exchange it for short-lived credentials from cloud or external services. This reduces reliance on long-lived keys, yet it is only safe when trust policies check the right claims.

Useful claims vary by platform and include issuer, audience, subject, repository, repository owner, workflow, ref, environment, event, or actor. Not all platforms provide the same fields or guarantee identical semantics. Read the documentation of both the issuer and target provider, then bind attributes matching the granted operation.

Conceptual policy example:

```text
Allow deploy identity only when:
  issuer       = trusted CI issuer
  audience     = deployment service
  repository   = approved repository
  workflow     = approved release workflow
  ref          = protected release ref
  environment  = production
```

This is a logical description, not concrete trust policy syntax. An actual policy must use claims genuinely provided by the token issuer. Checking only repository without binding workflow or ref lets many other jobs in the same repository receive the same permissions. If the subject changes according to platform formatting, policies may become unintentionally too broad or too narrow; test sample tokens and inspect authorization decision logs.

Do not include actor as the sole condition in a trust policy. An actor can initiate an event while the job still runs a different workflow or code. Use claims reflecting execution source and context, then add user approvals at the environment layer where needed.

## 14. Decision matrix for events, source code, and identities

The table below can serve as a starting point for building a policy matrix. Operations teams should tailor it by repository, product type, platform, and risk level.

| Event | Allowed code to run | Secrets and identity | Permitted targets |
|---|---|---|---|
| External pull request | Proposed code, in isolated runner | No release secrets; read-only token | Check reports and PR statuses |
| Internal pull request | Proposed code after checks; permissions still restricted | Read token or minimal reporting rights | Review reports; no deploy |
| Unprotected branch push | Branch commits, per dev policy | Limited build identity; no production credentials | Experimental artifacts or dedicated dev registry |
| Protected branch push | Commits past review and gates | Build identity with scoped artifact write rights | Build/release registry per policy |
| Protected tag/release | Verified target commit | Conditional release/signing identity; separate approval | Release registry; deploy after gates |
| Manual run | Verified ref/commit and allowlisted inputs | Dedicated job identity; initiator does not replace approver | Permitted environment after approval |
| Schedule | Reviewed workflow revision on designated source | Minimal service identity, short-lived credentials | Reports, scans, or maintenance per task |
| Webhook | Authenticated payload; referenced object verified | Dedicated job identity, do not trust payload for permissions | Only policy-permitted resources |
| Workflow completion | Verified source run and artifacts | Task-scoped consumer identity | Next step after checking provenance and gates |

The key point of the matrix is the relationship between code source, trigger, and permissions. If an event can run untrusted code, the corresponding job must not hold privileges that cause major impact if that code is controlled by an attacker. When elevating trust, there must be a clear handoff point: review, merge into a protected branch, rebuild from the approved commit, artifact verification, and approval.

## 15. Pseudocode example for per-event separation

The following example illustrates a platform-independent concept. Trigger names, conditions, and permissions must be adapted to the specific CI provider.

```yaml
jobs:
  pull_request_validation:
    on: pull_request
    source: proposed_commit
    runner: ephemeral_untrusted
    permissions:
      repository: read
      pull_request_status: write_scoped
    secrets: none
    steps:
      - validate_workflow_changes
      - run_tests
      - run_static_analysis
      - publish_review_report

  protected_build:
    on: protected_branch_push
    source: verified_commit_sha
    runner: ephemeral_build
    permissions:
      repository: read
      build_registry: write_scoped
    identity: build_identity
    steps:
      - checkout_verified_commit
      - resolve_locked_dependencies
      - build_once
      - generate_sbom_and_provenance
      - publish_immutable_digest

  release_deploy:
    on: protected_release_tag
    source: verified_release_commit
    runner: ephemeral_deploy
    permissions:
      release_registry: read_scoped
      production: environment_scoped
    identity: short_lived_deploy_identity
    approval: required
    steps:
      - verify_tag_and_commit
      - verify_artifact_digest_signature_and_provenance
      - evaluate_security_gate
      - deploy_exact_approved_digest
      - record_deployment_evidence
```

The example demonstrates three trust domains. Pull requests only run checks and produce reports. Protected branch builds produce artifacts with digests and provenance. Releases verify tags, commits, and artifacts before obtaining a short-lived deployment identity. Permissions are granted per job and purpose, while production conditions require independent approval.

## 16. Auditing events and investigating anomalies

To investigate a run, logs must link the event, actor, source revision, workflow revision, job identity, and artifact. A useful record should contain:

- Event type, event ID, timestamp, and sender source.
- Initiating actor or application, plus verified identity if available.
- Repository, ref, commit SHA, and relevant merge/tag details.
- Workflow revision, job, runner image, and action/plugin revisions.
- Token permissions or OIDC claims used, without storing secret credentials.
- Secret scope or requested secrets manager identity; record only necessary access metadata.
- Security gates, check results, approvals, and exceptions.
- Artifact ID, digest, signature, provenance, and deployment environment.

When detecting a job running with incorrect permissions or an unexpected event triggering a release, halt related runs, revoke potentially affected credentials, identify created artifacts, and inspect environments that received artifacts. Comparing event payloads, workflow revisions, source SHAs, and identity claims helps determine whether the deviation came from the trigger, configuration, permissions, or intermediate data.

Do not write tokens, private keys, secrets, or full sensitive payloads to logs. Store IDs, hashes, or minimal fields necessary for traceability. Protect logs from tampering by the audited job itself and restrict who can view sensitive details.

## 17. Review checklist when adding or changing triggers

Before enabling a trigger or modifying conditions, verify:

- [ ] Who can create the event and which payload fields they control have been identified.
- [ ] The exact source revision and workflow revision to be executed have been identified.
- [ ] Code from pull requests or external sources runs in isolated runners with least privilege.
- [ ] No release secrets or production credentials are granted to jobs processing untrusted code.
- [ ] Branch, tag, repository, and event conditions are verified against trusted metadata.
- [ ] Manual inputs and webhook payloads are checked for type, range, signature, and freshness as needed.
- [ ] Job identities are provisioned per task, with short-lived tokens and narrow trust policies.
- [ ] OIDC claims bind the right repository, workflow, ref, and environment per platform capabilities.
- [ ] Workflows triggered by other workflows verify source runs, producers, and artifacts.
- [ ] Production approvals are bound to specific artifact digests and recorded.
- [ ] Logs capture event, actor, commit, workflow, identity, gates, and deployment outcomes.
- [ ] When verification data is missing or policies fail, the pipeline stops according to defined behavior.

## 18. Implementation principles

Design triggers based on the source and trust level of the content to be executed. Separately identify actor, commit, workflow revision, and job identity; then grant least privilege per task. Pull requests and webhooks must be treated as untrusted input sources until verified; pushes, tags, schedules, and manual actions also require appropriate protective conditions. Do not let event types or the person clicking run automatically determine production permissions.

A secure pipeline maintains an auditable link between events, executed code, granted identities, produced artifacts, and affected environments. When each link is verified independently, the pipeline can handle diverse events while preserving trust boundaries and limiting the blast radius of a compromised run.
