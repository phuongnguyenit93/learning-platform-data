# Classifying push, pull request, tag, schedule, and manual triggers

A trigger is the condition that causes a pipeline to start running. In CI/CD, the same workflow can be triggered by source code changes, merge requests, release tag creation, periodic schedules, or operator actions. Each event type has a different origin, context, initiating identity, and trust level. If a pipeline treats all runs as equivalent, a low-trust event can inadvertently receive permissions or secrets intended only for the release process.

Trigger classification helps determine accurately why the pipeline ran, which code will be checked, which permissions are granted, and which steps are allowed to proceed. Three concepts must be distinguished:

- **Event:** what happened, such as a commit pushed to a branch or a pull request opened.
- **Trigger:** the rule selecting which events will launch a workflow and in what context.
- **Authorization decision:** the policy determining which data a job may read, which secrets it may use, or which artifact or environment it may publish or deploy to.

The fact that a workflow was triggered successfully does not mean the event is trustworthy or permitted to release. The pipeline must evaluate the event source, actor, repository, ref, commit, review status, and protection conditions before granting permissions.

## 1. Classifying the five main trigger types

| Trigger type | Typical event | Common purpose | Control points |
|---|---|---|---|
| Push | Commit pushed to a branch or tag | Run tests, build, and check changes after repository updates | Branch/ref, commit, pusher, force push, job permissions |
| Pull request | Open, update, synchronize, or change merge request status | Check code before merging | Source repository, fork, head/base ref, token permissions, secrets, and review status |
| Tag | Tag created or pushed to the repository | Identify version, create release and release artifacts | Tag creation permissions, tag protection rules, target commit, signature, and immutability |
| Schedule | Scheduled time reached | Periodic scanning, report updates, drift checks, or maintenance | Automated job permissions, workflow on default branch, overlapping runs, and input trustworthiness |
| Manual | Operator actively requests workflow run | Run maintenance tasks, controlled releases, or incident handling | Runner identity, access rights, selected ref, inputs, and environment approval |

A repository can use multiple trigger types for different stages. For example, a push to a feature branch only runs checks; a pull request runs tests and security scans; a push to the main branch after merging builds a candidate artifact; a protected tag triggers the release process; production deployment requires artifact verification and approval. A schedule can run nightly dependency scans, while a manual trigger supports controlled operational tasks.

Do not use the trigger name as sole evidence of trust. A push to the main branch may come from a compromised account; a tag with a valid version name may point to an unreviewed commit; a manual run may be initiated by someone without authority to approve production.

## 2. Context model of an event

When a pipeline receives an event, context fields affecting security decisions must be identified. Specific field names depend on the platform, but typically include:

| Context field | Meaning | Verification questions |
|---|---|---|
| Event type | Triggering event type | Is it push, pull request, tag, schedule, or manual? |
| Actor | Initiating user or identity | Is this identity permitted to perform the action? |
| Repository | Involved source repository | Is this repository permitted to run the workflow? |
| Source repository | Repository submitting the change, especially with forks | Is the source within the organization and trust domain? |
| Base ref | Target branch or ref | Which branch will the change be merged into? |
| Head ref | Branch or ref containing the change | Where does the code being checked come from? |
| Commit SHA | Specific content identifier | Does the job check out the exact commit of the event? |
| Tag/ref | Created or updated ref name | Is the ref protected and pointing to a valid commit? |
| Workflow identity | Executed workflow and definition version | Does the workflow come from a trusted branch or commit? |
| Inputs | Parameters provided by user or event | Has the data been properly validated, bounded, and encoded? |
| Environment | Target environment of the job | Does it require approval and a dedicated identity? |

At a minimum, record the event type, actor, repository, ref, commit SHA, workflow run ID, and relevant environment so decisions can be traced back. For pull requests, record the source repository, head SHA, and base SHA as well. For tags, record the tag name and the commit the tag points to. For manual triggers, record the runner and the accepted inputs.

Do not use branch or tag names as content identifiers. Ref names can move over time; the commit SHA or digest is the concrete identifier that must be linked with check results and artifacts. If a job re-runs after a ref has changed, it must be clearly determined which commit the pipeline is checking.

## 3. Push: handling changes pushed to the repository

A push occurs when one or more commits are updated on a branch or tag. This is a common trigger for running builds and tests after repository changes.

### 3.1 Distinguishing branch push from tag push

A push to a branch typically serves continuous verification. A push to a tag is usually tied to versioning or releasing. Although both can appear as push events on a platform, the two flows have different purposes and permissions.

- **Branch push:** runs lint, unit tests, SAST, secret scanning, and required checks. Pushing to a feature branch should not automatically receive release secrets or production deployment permissions.
- **Protected branch push:** can trigger a candidate build after changes meet review and branch protection requirements. Verify the commit and check statuses before publishing.
- **Tag push:** should go through a dedicated release policy, checking the tag, target commit, and tag creation permissions before granting publish permissions.

Branch filters help reduce run counts and scope workflows by ref. However, filters do not replace branch protection or access controls. A workflow that only runs on the main branch can still be insecure if anyone can push directly to that branch or modify the workflow.

### 3.2 Push controls

- Check out the event's specific commit SHA and record that SHA in build metadata.
- Restrict which branches are allowed to trigger publish or deploy jobs.
- Protect the main branch with required reviews, status checks, and push permission restrictions.
- Handle force pushes, branch deletions, and abnormal ref updates; do not release when a ref has been deleted or its state does not meet policy.
- Do not grant release secrets to jobs checking untrusted branches.
- Scope token permissions per job and allow write access only at steps that truly need it.
- Separate candidate builds from official publishing; artifacts must have digests and provenance.

### 3.3 Example

A push to the `feature/payment-timeout` branch only runs code checks and tests. After the pull request is reviewed and merged into the main branch, the corresponding push can trigger a build from the commit on the protected branch. The build job produces the artifact and check results. The publish job only proceeds when gates pass and the publish identity has write permission to the appropriate registry.

Do not infer that every push to the main branch has been reviewed solely from the branch name. Verify repository protection policies and audit logs of the merge or push operation.

## 4. Pull request: checking code before merging

A pull request is a request to bring changes from a head ref into a base ref. This is a critical point for detecting bugs and risks before code enters a protected branch. At the same time, code in a pull request must be treated as untrusted input until reviewed and accepted.

Pull requests can come from the same repository or from a fork. With forks, the submitter usually lacks write access to the target repository, but the target repository's workflow may execute scripts and dependencies they provide. Therefore, the trust boundary lies in the checked code and the commands that code can invoke.

### 4.1 Stages of a pull request

| Event or status | Meaning | Appropriate checks |
|---|---|---|
| Opened | Pull request is created | Check configuration, tests, code and dependency scans |
| Synchronize/updated | Head commit changes | Re-run checks on the new commit |
| Reopened | Pull request is reopened | Verify status and run required checks |
| Ready for review | Author requests review | Ensure required checks have run |
| Review submitted | Review decision made | Check reviewer count and roles per policy |
| Closed/merged | Pull request closed or merged | Record outcome; only valid merge flows can open release stages |

Event names and statuses may vary across platforms. Map actual events to the organization's review process.

### 4.2 Pull requests from forks

For pull requests from forks, apply these controls:

- Grant only necessary read permissions to the job token.
- Do not grant repository secrets, cloud credentials, signing keys, or publish tokens to jobs running untrusted code.
- Use ephemeral and isolated runners; do not share workspaces or writable caches with release jobs.
- Restrict network egress to reduce the ability to exfiltrate data.
- Treat build scripts, tests, package manager hooks, and actions as executable code.
- Do not let fork jobs modify release state or write official artifacts.
- Only transition to privileged stages after changes are reviewed and merged into a protected ref.

Do not assume a pull request is safe just because the submitter has an account or the code comes from a public repository.

### 4.3 Caution with privileged-context triggers

Some platforms provide triggers that run workflows in the context of the target repository, which may hold higher permissions and secrets than normal pull request workflows. For example, in GitHub Actions, `pull_request_target` runs the workflow in the context of the base branch. If the workflow checks out and executes code from an untrusted pull request, that code can access high-privilege tokens or secrets.

If this type of trigger is needed to label, comment, or manage metadata, keep the work within safe operations on event data. Do not check out and run scripts, package hooks, or binaries provided by the pull request in a job with base repository permissions. To test pull request code, use the `pull_request` flow with restricted permissions and an isolated environment.

### 4.4 Selecting exact commits and refs

A pull request has at least two sides: base and head. The pipeline must record the source repository, head SHA, and base SHA. Platforms may create a temporary merge ref to test the merge result; know whether the job is checking the head commit or the merge result.

Do not check out by branch name, which can change between event creation and job execution. Using a specific SHA ensures test results, scans, and artifacts are bound to the same content. When a pull request is updated, results from an older commit must not be treated as evidence for the new commit.

## 5. Tag: versioning and triggering releases

Tags are often used to mark versions like `v2.4.0` or release milestones. A tag can trigger building, packaging, artifact signing, publishing to a registry, and release creation. Due to the high impact of this flow, permissions to create and modify tags must be protected.

### 5.1 Why tags need a dedicated policy

A tag name is a ref that can be created, updated, or deleted depending on platform permissions. If the pipeline only checks the tag name against a version pattern and then publishes, someone with tag creation rights could point a tag to an unreviewed commit or an old commit with insecure code.

Do not treat a tag name as proof that the commit was approved. Verify that:

- The tag was created by an identity with release authority.
- The tag matches an allowed naming pattern and does not duplicate or replace an already-released version.
- The tag points to a specific commit that has been reviewed and lies in the history of a protected release branch.
- The commit and tag meet signature requirements if the organization enforces signed commits or signed tags.
- Required security gates have completed on that exact commit.
- Artifacts are identified by digest and provenance linked to the commit, tag, builder, and workflow.

### 5.2 Protecting tags

- Use rulesets or equivalent tag protection to restrict who can create, update, or delete release tags.
- Separate tag creation permissions from repository administration permissions where supported by the platform.
- Prohibit or restrict force-updating and deleting already-published release tags.
- Verify the tag's target commit before building or publishing.
- Do not allow arbitrary tags to trigger jobs with signing or production deployment permissions.
- Audit tag creator, timestamp, target commit, and release run.
- Store artifacts by digest; do not rely solely on mutable tags or package names.

### 5.3 Reference release process

1. Changes are reviewed and merged into a protected release branch.
2. An authorized person creates a tag following versioning rules.
3. The tag trigger starts the release pipeline.
4. The pipeline verifies the tag creator identity, protection rules, target commit, and gates.
5. Build from the verified commit, generating SBOM and provenance.
6. Artifacts are signed and published by a job with restricted permissions.
7. The release is recorded with tag, commit SHA, digest, and audit trail.
8. The deploy step re-verifies the artifact and environment approvals.

If a tag is created incorrectly or an issue is discovered post-release, establish a process to revoke or mark the release invalid. Do not silently move a tag to alter the contents of a distributed version.

## 6. Schedule: running workflows on a schedule

Schedule triggers pipelines based on time, commonly used for periodic tasks such as dependency scanning, secret checks, configuration reviews, certificate verification, drift detection, or compliance reporting.

Unlike push and pull request, a schedule can run when there are no code changes. Therefore, it is an automated trigger source that must be managed as an independent workload.

### 6.1 Characteristics and risks

- Scheduled workflows may run on the workflow version in the repository's default branch, depending on the platform.
- A workflow change on the default branch can affect all subsequent runs.
- Scheduled jobs can receive secrets and credentials if configured to grant access.
- Multiple runs may overlap if tasks run long or schedules are too frequent.
- External inputs such as advisories, package metadata, or APIs can change between runs.
- An automated job may keep running after its creator or owner changes teams.

### 6.2 Schedule controls

- Protect scheduled workflows with reviews and restricted edit permissions.
- Use a dedicated identity and least privilege; grant secrets only if the task truly requires them.
- Use OIDC or short-lived credentials for cloud and registry access.
- Limit concurrency to prevent two runs of the same task from overwriting data or deploying simultaneously.
- Set appropriate timeouts, retries, and resource limits.
- Record the workflow's commit SHA and processed inputs.
- Pin tool, action, and dependency versions; do not use uncontrolled sources or floating tags.
- Configure alerts when scheduled runs fail consecutively or fail to run within the expected interval.
- Review schedules, owners, and permissions when tasks are no longer needed.

Schedules should be designed for safe re-execution. If a job generates reports or updates metadata, handle idempotency. If a job can publish or deploy, require explicit conditions and corresponding approvals; reaching a scheduled time is not an approval.

### 6.3 Example

A workflow runs dependency scanning every morning. The job uses an ephemeral runner, checks out the default branch commit, fetches dependencies from an approved registry, and generates a report. The job has read access to the repository and writes results to the reporting system. It has no permission to publish packages or deploy to production. If a critical dependency is found, the workflow creates an alert or ticket via a limited-privilege integration.

## 7. Manual: triggering on operator request

A manual trigger allows authorized users to run a workflow on demand. This can be for maintenance operations, re-running checks, creating releases, or controlled deployments. Because an initiator is involved, manual triggers often feel more trustworthy, yet the runner's identity and input data must still be verified.

### 7.1 Verifying the initiator

- Define the role required to run the workflow.
- Restrict permission to run sensitive workflows to appropriate groups.
- Record the actor, timestamp, repository, ref, workflow run ID, and inputs.
- For production, require environment approval or an independent process per policy.
- Do not treat a user clicking the run button as proof they have authority to approve a release.

### 7.2 Controlling the selected ref

Some platforms let users choose a branch or ref when running a workflow manually. If a workflow can run from an unprotected branch, the executed workflow definition and code may differ from the reviewed version.

For sensitive tasks:

- Accept only refs in an allowlist, such as a protected release branch or valid tag.
- Verify the commit SHA and review status before granting high privileges.
- Do not let users enter an arbitrary ref name and automatically deploy to production.
- If testing on another branch is needed, run in an isolated environment without production permissions.
- Clearly record the accepted ref and SHA in the audit log.

### 7.3 Validating inputs

Manual trigger inputs are untrusted input data, even when the runner is an internal employee. You must:

- Define data types, maximum lengths, default values, and allowed value sets.
- Use allowlists for environments, regions, services, or actions.
- Validate inputs on the workflow side before using them in shells, commands, paths, or queries.
- Avoid concatenating input strings directly into shell commands; pass data via properly quoted variables or parameterized APIs.
- Do not accept secrets directly via visible inputs or values logged in workflow history.
- Do not allow arbitrary inputs to alter permissions, trusted endpoints, or security policies.
- Log accepted inputs to audit, stripping or masking sensitive data.

For example, if a workflow allows selecting an environment, the allowed set should be restricted to `staging` or `production`. Selecting `production` must go through approvals and environment policy, rather than relying solely on user-entered input.

## 8. Comparing trust levels and permissions across triggers

The table below provides design guidance. Specific permissions also depend on the platform, repository, workflow configuration, and organizational policy.

| Trigger | Default input trust level | Target default permissions | Can publish/deploy? |
|---|---|---|---|
| Push to feature branch | Low to medium; code may be unreviewed | Read source, run tests, scan | No |
| Push to protected branch | Higher if branch protection is enforced | Build and produce candidate artifacts with limited permissions | Conditional publish after gates; deploy per dedicated policy |
| Pull request from fork | Untrusted | Read-only, isolated runner, no release secrets | No |
| Internal pull request | Code must still be treated as unapproved until reviewed | Minimal check permissions | Not automatically just for being in the same org |
| Protected release tag | Can be trusted after verifying actor, tag, and commit | Dedicated release job, limited signing/publish rights | Yes, after verification and gates |
| Schedule | Trusted per controlled workflow and inputs; automated run | Permissions scoped to periodic task | Only if task and policy allow |
| Manual | Depends on actor, ref, inputs, and approvals | Role- and environment-scoped permissions | Conditional, usually requires independent approval |

A useful principle is separating **permission to run checks**, **permission to build artifacts**, **permission to publish**, and **permission to deploy** into distinct decisions. A trigger may be permitted to launch tests without having permission to publish artifacts. Elevated permissions should only be granted at the required job after trust conditions are verified.

## 9. Designing branch, tag, and event type filters

Trigger filters help avoid unnecessary workflow runs and narrow activation paths. However, filters are routing conditions, not authentication or authorization boundaries.

When designing filters:

- Explicitly declare which branches or tags trigger the workflow.
- Check how the platform interprets wildcards, patterns, and precedence.
- Determine behavior when a ref is deleted or force-updated.
- Do not assume branch filters simultaneously protect tags; many platforms configure branch and tag filters separately.
- Avoid overly broad patterns like all tags or all branches for jobs with release privileges.
- Test cases where branch/tag names contain special characters or collide with other conventions.
- Ensure workflow filter changes are reviewed as security changes.
- Enforce policy checks to detect new triggers that expand execution scope or privileges.

Illustrative GitHub Actions configuration example:

~~~yaml
name: Verify changes

on:
  push:
    branches:
      - main
      - "release/**"
  pull_request:
    branches:
      - main

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout exact event revision
        uses: actions/checkout@<PINNED_COMMIT_SHA>
      - name: Run tests
        run: ./scripts/test.sh
~~~

This is an illustrative configuration. The `<PINNED_COMMIT_SHA>` value must be replaced with a full commit hash verified and approved by the organization. Real configurations need runner versions, dependency controls, timeouts, caches, and project-specific security gates. Declaring `contents: read` scopes the platform-issued token to this permission, but does not automatically restrict other credentials the job might receive.

## 10. Avoiding mis-scoped permissions from event context

Many security flaws occur when workflows check only the event name without checking context. For instance, "only run when event is push" is insufficient to prove a commit came from a protected branch. "Only run when tag starts with `v`" is insufficient to prove an authorized person created the tag. "Only run on manual trigger" is insufficient to prove the actor is authorized to deploy.

Before granting permissions, verify a set of conditions:

1. Event type matches the task.
2. Repository and source repository are within allowed scope.
3. Actor has authority for the action or only launches low-privilege checks.
4. Ref and commit comply with policy.
5. Workflow definition comes from a reviewed revision.
6. Mandatory security gates have passed.
7. Credentials are granted only to the specific job and time needed.
8. Environment approval is satisfied for high-impact tasks.

Do not place critical authorization logic solely in a conditional expression easily altered by the same person who can edit the workflow. For sensitive decisions, use branch protection, rulesets, environment protection, or policies at an independent administrative layer where supported by the platform.

## 11. Preventing duplicate runs, concurrency, and event replay

A trigger may be delivered multiple times, a workflow may be re-run manually, or two close events may spawn concurrent jobs. This affects both availability and integrity.

Controls:

- Use concurrency groups scoped by repository, workflow, branch, or environment to prevent two simultaneous deployments.
- Design jobs to be idempotent where possible; re-runs must not create duplicate releases or overwrite other artifacts.
- Use commit SHAs and digests to identify content rather than mutable tags or branches.
- Check delivery IDs or nonces if webhook integrations support anti-replay mechanisms.
- Set appropriate timeouts, bounded retries, and backoff.
- Do not automatically retry unsafe operations like resource deletion or production deployment without verifying current state.
- Record re-runs, actors, and reasons for audit purposes.

For releases, prevent an already-published tag or version from being re-released with different content. Use immutable registries, overwrite-rejection rules, or release workflows requiring a new version.

## 12. Linking triggers with security gates

Triggers determine when a workflow starts; security gates determine conditions for the workflow to continue. Both mechanisms must be designed together.

| Stage | Common triggers | Gates to satisfy |
|---|---|---|
| Change verification | Pull request or branch push | Policy review, tests, SAST, secret scanning, workflow checks |
| Candidate build | Push to protected branch | Valid commit, verified dependencies, successful build |
| Release | Protected tag or controlled release workflow | Valid tag/commit, artifact scan, SBOM, provenance, and signature |
| Deploy staging | Published candidate artifact | Valid digest and provenance, staging policy passed |
| Deploy production | Approved release or controlled manual trigger | Verify signer/builder, independent approval, environment policy |
| Periodic scanning | Schedule | Trusted inputs and tools, results stored and alerts handled |
| Maintenance task | Manual trigger | Valid actor, input allowlist, least privilege, and audit |

A job should not be permitted to bypass gates merely because the trigger came from the main branch or a user selected production. Gates must check actual artifact evidence and check results. If a gate is bypassed via exception, require an accountable owner, reason, scope, and expiration.

## 13. Auditing triggers and authorization decisions

Auditing must enable investigating both why a workflow ran and why it was allowed to perform an action. Fields to record include:

- Event type and time received.
- Initiating actor or service identity.
- Source repository and target repository.
- Base ref, head ref, tag, or branch.
- Relevant commit SHA or digest.
- Workflow file, revision, and run ID.
- Accepted, rejected, or normalized inputs.
- Permissions or workload identity granted to each job.
- Referenced secrets/credentials by identifier name, without recording values.
- Security gate, approval, and policy results.
- Artifact digest, provenance, and signatures if applicable.
- Deployment environment, approver, outcome, and rollback actions.

Logs must be protected from tampering by identities authorized to run workflows or deploy. Synchronized timestamps and correlated IDs across the repository, CI/CD, registry, and cloud systems allow tracing a deployment back to its initial trigger.

Do not log tokens, private keys, webhook secrets, or sensitive input values. If inputs may contain confidential data, log only necessary metadata or masked values per policy.

## 14. Testing trigger configurations

Trigger configurations must be tested when newly created and whenever modified. A test matrix can be built:

| Test case | Expected result |
|---|---|
| Push to feature branch | Runs checks, no release secrets |
| Push to protected branch after valid merge | Runs candidate build and gates per policy |
| Push to branch not in allowlist | Does not trigger sensitive jobs |
| Pull request from fork | Runs checks with restricted permissions and isolated runner |
| Pull request updates head SHA | Re-runs checks for the new commit |
| Unreviewed pull request | Does not publish or deploy |
| Trigger with privileged context | Does not execute untrusted pull request code |
| Unprotected tag or tag pointing to invalid commit | Rejects release |
| Valid tag but gates have not passed | Does not publish official artifact |
| Overlapping schedule runs | Concurrency and idempotency prevent unintended side effects |
| Manual trigger from unauthorized actor | Rejects or allows only low-privilege tasks |
| Manual input outside allowlist | Rejects before running sensitive operations |
| Manual production deploy without approval | Does not deploy |
| Workflow re-run | Audits run and prevents duplicate releases or artifact replacement |

Test both allowed paths and paths that must be denied. Merely proving a pipeline runs successfully is insufficient to verify security; you must prove that events in the wrong context do not receive elevated privileges.

## 15. Secure trigger design workflow

The following sequence can be applied to each workflow:

1. **Define purpose:** is the workflow for verification, build, release, deploy, periodic scanning, or maintenance?
2. **Choose appropriate events:** push, pull request, tag, schedule, or manual.
3. **Describe trust sources:** who can create the event, which repositories/refs are allowed, and which data is untrusted?
4. **Determine least privilege:** what read, write, secret, registry, or environment access does the job need?
5. **Design filters:** branch, tag, event type, and input allowlists.
6. **Separate jobs by trust level:** isolate untrusted code checks from publish and deploy.
7. **Place gates:** review, scan, provenance, signature, approval, and environment policies.
8. **Protect against repetition:** concurrency, idempotency, timeouts, and retries.
9. **Log audit trail:** actor, ref, SHA, workflow revision, permissions, gates, and outcome.
10. **Test:** verify both valid events and rejected events.
11. **Re-review:** update when repositories, permissions, workflows, or release processes change.

Reference flow:

~~~mermaid
flowchart TD
    A["Receive event"] --> B["Classify event and actor"]
    B --> C["Verify repository, ref, SHA, and inputs"]
    C --> D{"Context allowed?"}
    D -->|No| E["Reject and log audit"]
    D -->|Yes| F["Run job with least privilege"]
    F --> G["Execute security gates"]
    G --> H{"Gates pass?"}
    H -->|No| I["Stop, report, and log audit"]
    H -->|Yes| J["Evaluate publish/deploy permissions"]
    J --> K{"Approval required?"}
    K -->|Yes| L["Wait for environment approval"]
    K -->|No| M["Proceed per policy"]
    L --> N["Execute permitted task"]
    M --> N
    N --> O["Record artifact, digest, and result"]
~~~

The diagram is a general model. In actual implementations, context and permission checks should be enforced at both workflow and job levels; high-impact steps require independently protected policies if supported by the platform.

## 16. Common mistakes

- **Treating all triggers as equally trusted:** granting secrets or publish permissions to jobs that only need to run tests.
- **Treating push to main as proof of review:** bypassing branch protection and merge operation audits.
- **Running fork code in high-privilege jobs:** letting untrusted scripts or dependencies access credentials.
- **Using privileged triggers to check pull requests:** checking out and executing head code in a context with secrets.
- **Trusting tag names:** failing to verify actor, target commit, tag protection, or gates.
- **Giving schedules overly broad permissions:** automated periodic jobs holding long-lived administrative credentials.
- **Treating manual runs as approvals:** the initiator may not be authorized to approve.
- **Failing to validate inputs:** passing user-supplied strings into shells, paths, or APIs without checks.
- **Using mutable refs:** check results and artifacts are not bound to specific commits.
- **Ignoring concurrency:** two runs simultaneously publishing or deploying and overwriting state.
- **Testing only happy paths:** failing to prove invalid events are rejected.
- **Omitting context logs:** after an incident, inability to determine the actor, ref, SHA, or why a job was granted permissions.

## 17. Completion criteria for a trigger classification pass

A workflow can be considered to have a sufficiently clear trigger design when:

1. Event types and purposes for each run are defined.
2. Actor, repository, source repository, ref, commit, and inputs are checked appropriately.
3. Trust levels of each code source are described.
4. Jobs handling untrusted code do not receive secrets or release permissions.
5. Release tags and branches are protected and linked to verified commits.
6. Schedules have owners, dedicated permissions, concurrency controls, and monitoring.
7. Manual triggers check actor, ref, inputs, and environment approvals.
8. Security gates are separated from launch conditions.
9. Audit logs suffice to trace from trigger to artifact and deployment.
10. Tests exist for both allowed and denied cases.

If an event source or effective permission cannot be verified, document the gap and keep the job at low privilege until evidence is obtained. Do not elevate permissions merely to fix a failing workflow without understanding the root cause.

## 18. Frameworks and reference documentation

The following resources support trigger design and workflow protection:

- **GitHub Actions – Events that trigger workflows:** describes event types and trigger configuration.
- **GitHub Actions – Secure use reference:** guidance on securing workflows, actions, tokens, and input data.
- **GitHub Actions – Workflow syntax:** reference for configuring events, branch/tag filters, schedules, workflow dispatch, and permissions.
- **GitHub Docs – About protected branches and rulesets:** branch and tag protection mechanisms.
- **OWASP CI/CD Security Cheat Sheet:** CI/CD pipeline risks and mitigation measures.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** practices for securing software development and release processes.

Specific field names and behaviors may vary across CI/CD platforms. Consult current platform documentation and test actual configurations. The goal is to ensure each trigger launches only work appropriate to its event source, receives only required permissions, and leaves complete audit evidence.
