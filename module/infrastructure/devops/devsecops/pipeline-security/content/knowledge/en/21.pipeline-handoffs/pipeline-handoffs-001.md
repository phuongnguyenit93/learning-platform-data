# Trust Boundaries When Calling Shared Pipelines or Cross-Repository Pipelines

CI/CD pipelines frequently invoke shared workflows, pipelines in other repositories, or build services managed by a platform team. This structure helps standardize builds, scanning, artifact signing, and deployment, but it also introduces additional trust boundaries. A repository calling an external pipeline is granting external code and workflows permission to run within its context. If a shared pipeline is modified, referenced without pinning, receives unsafe inputs, or is granted overly broad secrets, the impact can spread across multiple repositories and environments.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, it is necessary to clearly identify the caller, the callee, the owner of each workflow part, execution identities, permissions, and data crossing the boundary. Shared pipelines must only receive least-privilege permissions, verified versions, and inputs governed by a clear contract. The caller must verify the source and version of the callee; the callee must authenticate the caller and not implicitly trust every parameter, artifact, or event payload it receives. Each invocation must leave evidence of the workflow revision, identity, permissions, inputs, outputs, and outcome.

## 1. Identifying Trust Boundaries

A pipeline calling a workflow in another repository may involve multiple owners and permission domains:

- **Caller repository:** contains application code, the triggering workflow, and input configurations.
- **Reusable workflow repository:** where the platform or security team manages shared workflows.
- **Action/plugin repository:** stores logic invoked by workflows at each step.
- **Artifact/registry:** where the caller and callee exchange packages, images, reports, or bundles.
- **Identity/secret provider:** issues tokens, secrets, and workload identities for each job.
- **Runner/pool:** where caller or callee code executes and may access the workspace/network.
- **Deployment environment:** where downstream workflows can modify infrastructure or release software.

Each domain has its own owner, policy, and trust level. Having repositories belong to the same organization does not mean every workflow within them is equally trustworthy. Experimental repositories, forks, partner projects, and production workflows must be classified separately.

| Boundary | Questions to Answer | Key Controls |
|---|---|---|
| Caller → callee | Who is allowed to call and which version? | Caller allowlist, revision pinning, review, and contract |
| Callee → runner | What code runs, under which user and permissions? | Runner isolation, image pinning, least privilege |
| Caller → secret | Which secrets are provided to the callee? | Explicit mapping, narrow scope, short lifetime |
| Caller ↔ callee inputs/outputs | What data is passed and can it be spoofed? | Schema/type validation, semantic checks, output validation |
| Pipeline → artifact store | Who can read/write which artifacts? | Repository scope, digest, immutable storage, provenance |
| Pipeline → deployment | Who has permission to deploy and under what conditions? | Protected environment, approval, OIDC trust policy |

## 2. Distinguishing Caller Identity from Callee Identity

The caller is the workflow or repository initiating the call. The callee is the shared workflow being executed. Both sides may run under the same CI platform, but they should not be treated as a single identity.

Record separately:

- Repository ID and owner of the caller.
- Workflow ID, revision, and run ID/attempt of the caller.
- Repository, workflow path, and revision of the callee.
- Specific job/step executing within the callee.
- Workload/service account identity and issuer/audience of the issued token.
- Runner pool, runner image digest, and environment.
- Which allowlist or trust policy authenticated the caller.

A callee may be invoked by multiple repositories. If the callee has publish or deploy permissions, it must know exactly which caller is requesting that action. Do not use repository name or display name as the sole identifier if the platform provides a stable ID.

## 3. Calling Pipelines Only from Approved Sources and Versions

A reference to a shared workflow or action is an execution dependency. If the caller references a moving branch or an overwritable tag, the same workflow file can run different code between two builds.

- Prefer pinning reusable workflows/actions to a full commit SHA or an immutable revision controlled by the organization.
- Verify the source repository, publisher/owner, and exact workflow path.
- Review workflow changes as privileged code changes; inspect permissions, secrets, runner, network, and deploy behavior.
- Use protected branches, required reviews, and code owners for shared pipeline repositories.
- Manage release versions and upgrade schedules; do not automatically pull `main`, `latest`, or mutable tags for sensitive pipelines.
- Store the actual callee revision that ran in the provenance/decision record.
- When updates are needed, open a pull request, evaluate the diff, and run compatibility tests before rollout.

SHA pinning fixes the content, but does not by itself prove the content is safe. Source verification, code review, and workflow permission controls are still required.

## 4. Trust Contract Between Caller and Callee

Shared pipelines should publish a clear contract so callers know the invocation conditions, required data, requested permissions, and expected results. The contract also helps the callee reject invalid invocations.

A contract should describe:

- Which callers/repositories/projects are allowed to use it.
- Supported workflow revisions and runners/environments.
- Inputs: names, types, limits, default values, and validation rules.
- Secrets: reference names, purpose, scope, lifetime, and which jobs may use them.
- Permissions: minimum API/registry/cloud permissions per job.
- Outputs: schema, meaning, origin, and verification method.
- Artifacts: type, target repository, digest, retention, and provenance.
- Failure conditions, timeouts, retries, and exception handling.
- Versioning, deprecation, compatibility, and change notifications.
- Owner, operational contact, and incident response process.

Do not use vague contracts such as "needs repository write permission." Specify exactly which repository, which API, which operation, and when that permission is needed.

## 5. Granting Least-Privilege Permissions to Reusable Workflows

A shared workflow may serve many callers, yet it does not need to receive the maximum permissions held by a caller. Permissions must be scoped per job and per action.

- Set default permissions to none or read-only if supported by the platform.
- Callers only grant required scopes; the callee must not escalate privileges beyond what the caller allows.
- Separate jobs for reading source, scanning, uploading reports, signing artifacts, and deploying.
- Scan jobs do not need source write or deploy permissions.
- Publish jobs only write to the designated repository/namespace.
- Deploy jobs only have access to a specific environment after approval.
- Avoid using organization-wide tokens or personal tokens with administrative privileges.
- Audit every permission change and every privilege requested by reusable workflows.

If a reusable workflow needs different permissions across stages, split it into separate jobs or workflows to limit credential lifetime and scope. Do not grant broad permissions to the entire workflow just because a final step needs them.

## 6. Passing Secrets Explicitly Without Inheriting All

Secrets are one of the most dangerous paths across boundaries. When a caller passes a secret to a callee, the callee and every step running in the corresponding context can access that secret.

- Only pass secrets that the callee actually needs.
- Use explicit mapping by name and purpose; avoid mechanisms that inherit all secrets such as `inherit` unless thoroughly evaluated and constrained.
- Separate secrets by environment; do not pass production secrets to routine scan or test workflows.
- Prefer OIDC/workload identity with trust conditions binding caller, callee, workflow, branch, and environment.
- Tokens must have minimal scope, the right audience, and a short lifetime.
- Do not pass secrets through regular inputs, outputs, artifacts, logs, or event payloads.
- Do not allow the callee to use caller-provided secrets for purposes outside the contract.
- If a secret is needed for a single job, inject it only into that job/step.

If a callee is invoked by multiple repositories, do not use a single shared secret with broad permissions for all callers. Use per-caller trust policies or project-scoped credentials instead. Record sanitized secret references and workload identities, never secret values.

## 7. Authenticating the Caller in Cross-Repository Pipelines

When a callee pipeline can be invoked from multiple repositories, it must verify the caller before performing sensitive actions. A workflow being triggered successfully does not prove the caller is authorized to publish or deploy.

Check against policy:

- Is the caller repository ID/namespace in the allowlist?
- Does the caller workflow match the expected ID/path/revision?
- Is the trigger from an allowed protected branch/tag or event?
- Did the source commit pass required reviews/checks according to policy?
- Is the caller permitted to request that specific environment or artifact repository?
- Do the workload identity claims match the expected issuer, audience, and subject?
- Do the inputs match assets the caller is permitted to operate on?

Do not check only the organization or domain name. An organization can contain experimental repositories or projects with differing privilege levels. For privileged operations, use stable repository/project identifiers and narrow trust policies.

## 8. Validating and Normalizing Inputs

Inputs from the caller are data that must be validated, even when the caller belongs to the same organization. A workflow may be triggered by a pull request, dispatch event, API, or a user who controls part of the parameters.

Apply controls:

- Declare explicit schema/types: string, boolean, number, enum, or object as supported by the platform.
- Restrict length, size, allowed characters, and element counts.
- Use allowlists for environment, registry, repository, branch, and deployment target.
- Canonicalize paths, artifact names, and identifiers before using them in shells/APIs.
- Do not interpolate inputs directly into shell commands or expressions that could cause command injection.
- Perform semantic checks: does the value belong to assets the caller is permitted to operate on?
- Reject invalid inputs instead of silently falling back to sensitive default values.
- Do not let the caller arbitrarily specify a role, signing key, secret name, or production environment if policy forbids it.

Data type checking alone is insufficient. A string `production` may be syntactically valid while the caller lacks permission to deploy to production. Both authorization and context must be verified.

## 9. Treating Outputs and Artifacts from the Callee as Data to Be Verified

The caller should not trust every output returned by a reusable workflow. If the callee is modified or compromised, outputs may contain a wrong digest, unsafe path, or forged status.

- Verify output schema and types.
- Check artifact digests by recomputing them or querying the registry.
- Verify provenance, signatures, and subject digests.
- Verify that output environments/repositories are within the allowlist.
- Do not execute scripts or binaries solely because the callee returned a path.
- Do not use outputs containing untrusted data as shell commands, SQL, URLs, or filenames without validation.
- Bind outputs to the caller run, callee run/attempt, and artifact ID.
- If outputs are missing or inconsistent, halt the handoff and investigate.

An output `success=true` only reflects the condition reported by the callee. The caller still needs to verify independent evidence for privileged actions such as signing, publishing, or deploying.

## 10. Controlling Checkout and Source Code in Reusable Workflows

A shared workflow may operate across two different repositories: the repository containing the workflow and the repository containing the application code. If not explicitly specified, the checkout step might pull the wrong source or workflow logic.

- Explicitly specify the repository and commit of the source to build/scan.
- Explicitly specify the revision of the reusable workflow/action being executed.
- Do not use the callee's default branch in place of the caller's source commit.
- If the callee checks out the caller's repository, verify the repository ID and SHA from a verified event.
- If the callee checks out a separate repository, pin the revision and verify the source as a dependency.
- Do not let caller inputs arbitrarily control accessible repositories/tokens.
- Record both the source revision and workflow revision in provenance.

A build could fetch the right source yet run a modified workflow definition, or run the right workflow yet check out the wrong source. Both revisions must be recorded and verified independently.

## 11. Being Cautious with Event Payloads and Workflow Expressions

Event payloads from pull requests, issues, dispatches, or webhooks can contain externally controlled data such as branch names, titles, labels, commit messages, or inputs. If inserted directly into a shell or expression, that data can alter commands or workflow logic.

- Do not interpolate titles, branch names, comments, or free-form inputs directly into shell scripts.
- Pass data via environment variables/parameters safely and quote properly according to shell rules.
- Enforce allowlists for ref names, environments, targets, and repositories.
- Use parameterized APIs instead of building URLs/commands from untrusted strings.
- Do not use event payloads as proof of identity; verify actor/claims through the platform.
- Restrict permissions of jobs processing payloads and do not grant production secrets.
- Review workflow triggers that may run in privileged contexts after a PR event.

A dangerous design example is taking a branch or title from an event and concatenating it into a shell command. A safer approach is to validate the value, pass it as a separate argument, and prevent the shell from interpreting it as syntax.

## 12. Protecting Runners and Networks Between Pipelines

A reusable workflow may run on caller-provided runners or runners managed by a platform team. Determine who controls the runner and what other jobs may run on it.

- Use ephemeral runners for jobs with secrets or publish/deploy permissions.
- Separate runner pools for untrusted code and release pipelines.
- Pin runner images/toolchains or record actual digests/versions.
- Do not mount the host root, Docker socket, or credential home into untrusted jobs.
- Restrict outbound network access to endpoints required for build/scan/publish.
- Clean up workspaces, processes, credential helpers, and caches after the job.
- Do not share writable caches between untrusted callers and privileged callees.
- Record runner ID, pool, image digest, network policy, and job/run ID.

If the callee runs on a caller's runner, do not assume the runner is protected merely because the shared workflow is managed by the platform team. Runner trust zones and inter-job isolation must be verified.

## 13. Handling Pull Requests/Forks Through Shared Workflows

Pull requests from forks can modify source code and parts of workflows or configurations read by the pipeline. If a downstream workflow has secrets or write permissions, calling a reusable workflow can create a privilege escalation path.

- Clearly distinguish which workflows run PR code and which workflows perform publish/deploy.
- Do not grant production secrets, signing keys, or broad write tokens to jobs processing forks.
- Scan PR code on isolated runners without unnecessary credentials.
- If report upload is needed, separate the report-receiving job from the source-executing job; validate reports before processing.
- Do not use artifacts from forks as configuration scripts for trusted jobs.
- Only promote artifacts from workflows/revisions that passed release policy.
- Use protected environments and approvals independent of PR state.
- Review triggers such as `workflow_run` or downstream events that might execute with higher privileges than the initial context.

Do not assume that a reviewed reusable workflow makes PR source code trustworthy. Workflow logic and input data are two separate objects that must be evaluated independently.

## 14. Boundaries When Using Pipelines from External Organizations or Providers

Pipelines outside the organization may be operated by partners or vendors. They must be evaluated as third-party services with execution privileges, code access, and potential receipt of internal data.

- Verify the legal entity/provider, source repository, publisher, and release process.
- Pin workflows/actions to immutable revisions.
- Identify what source code, artifacts, logs, and metadata are sent externally.
- Do not grant access to the entire organization if only one repository is needed.
- Bind OIDC trust to the specific issuer, audience, subject, repository, and workflow.
- Evaluate retention, data residency, telemetry, support access, and deletion processes.
- Maintain procedures to revoke integrations/tokens and halt pipelines if a provider is compromised.
- Retain audit logs of invocations, exchanged data, and executed actions.

If the identity or permission boundaries of an external pipeline cannot be verified, do not use it for artifact signing or production deployment.

## 15. Example Reusable Workflow with Explicit Permissions and Secrets

The GitHub Actions example below illustrates a caller pinning a reusable workflow to a commit SHA and passing a dedicated upload secret. Actual configurations must be adapted to repository, policy, and platform versions:

```yaml
name: application-ci

on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  scan:
    uses: example-org/secure-pipelines/.github/workflows/sast.yml@<full-commit-sha>
    permissions:
      contents: read
      security-events: write
    with:
      scan_mode: full
      report_format: sarif
    secrets:
      scanner_upload_token: ${{ secrets.SCANNER_UPLOAD_TOKEN }}
```

Points to review:

- `example-org/secure-pipelines` must be an approved repository.
- `<full-commit-sha>` must be replaced with a reviewed full SHA; do not use moving tags/branches.
- Permissions include only source read and necessary result upload permissions.
- The upload secret must be narrowly scoped to the scanner project; do not use `secrets: inherit` without justification and separate review.
- The callee must verify the caller and use the token only in the upload step.
- Jobs processing pull requests from forks must not receive credentials if the platform does not guarantee an appropriate trust boundary.

This example does not automatically solve all risks. Actual platform behavior regarding permission inheritance, secret availability, caller context, and runners must be verified.

## 16. Example Cross-Repository Pipeline with Verified Handoff

```mermaid
flowchart TD
    A[Caller repository workflow] --> B[Validate caller source and trigger]
    B --> C[Invoke pinned shared workflow]
    C --> D[Callee validates caller identity and inputs]
    D --> E[Run isolated scan/build with minimal permissions]
    E --> F[Create artifact and provenance]
    F --> G[Return digest and run-bound outputs]
    G --> H[Caller verifies schema, digest and attestation]
    H --> I{Trust checks pass?}
    I -->|No| J[Stop and record rejection]
    I -->|Yes| K[Continue to protected release gate]
```

The caller should not treat the callee's output as trustworthy solely because the invocation completed successfully. Verify the digest, attestation, and run/attempt linkage before promoting.

## 17. Testing Contracts and Changes in Shared Pipelines

Shared pipelines can affect multiple repositories. Before releasing a new version, both compatibility and security behavior must be tested.

- Test valid inputs, missing inputs, wrong types, and out-of-bounds inputs.
- Test that callers outside the allowlist are rejected.
- Verify that secrets are not granted when unneeded and do not appear in logs/outputs.
- Verify that each job's permissions match the contract.
- Verify output schemas, artifact digests, provenance subjects, and error states.
- Verify that timeouts, retries, cancellations, and expired artifacts do not lead to unsafe fallbacks.
- Verify that PRs/forks cannot access secrets or privileged jobs.
- Test backward/forward compatibility for callers and rollback procedures.
- Roll out to a pilot group of repositories before broad adoption.

Changes to permissions, secret mappings, runners, network, or deploy logic require separate security review. Document versions, migration notes, owners, and deprecation dates for callers.

## 18. Handling a Compromised Reusable Workflow or Source Pipeline

If a shared pipeline is found vulnerable or compromised, the blast radius may include every caller that ran that version.

1. Identify the repository/workflow revision and the timeframe during which the suspect version could have been invoked.
2. Pause new invocations or revoke affected revisions/permissions according to procedure.
3. Enumerate caller run IDs/attempts, runners, secret references, and generated artifacts.
4. Identify tokens, OIDC roles, registries, and environments accessible to the callee.
5. Revoke/rotate potentially exposed credentials; inspect audit logs of target services.
6. Quarantine artifacts, digests, and provenance produced by the suspect version.
7. Rebuild from a verified workflow revision on clean runners.
8. Notify caller owners via the internal incident process and track the status of each repository.
9. Release the fixed revision, require callers to pin the new version, and verify with contract tests.
10. Preserve evidence, impact scope, decisions, and lessons learned to update trust policies.

Do not simply update a tag and assume all callers are now using the safe version. Callers may still pin the old revision; query the revisions that actually ran and execute a clear migration plan.

## 19. Shared Pipeline Trust Boundary Checklist

- [ ] Caller, callee, owner, and trust zone of each repository are defined.
- [ ] Shared workflows/actions are pinned to a reviewed commit SHA or immutable revision.
- [ ] Source repository, publisher, workflow path, and workflow revision are verified.
- [ ] Contract defines caller allowlist, inputs/outputs, permissions, secrets, artifacts, and versioning.
- [ ] Caller/callee identities and runs/attempts are recorded separately.
- [ ] Default permissions are minimal; sensitive permissions are separated by job.
- [ ] Secrets are passed explicitly, narrowly scoped, and short-lived; full inheritance is avoided.
- [ ] OIDC trust policies bind issuer, audience, repository, workflow, branch, and environment.
- [ ] Inputs are validated for schema, bounds, and authorization; event payloads are not implicitly trusted.
- [ ] Outputs/artifacts are verified for schema, digest, signature, and provenance.
- [ ] Source revision and workflow revision are recorded separately in provenance.
- [ ] Runners/networks/caches are segmented by trust level; PR jobs do not use privileged runners.
- [ ] Artifacts from forks are not executed in contexts with secrets or deploy permissions.
- [ ] Cross-repository tokens only have read/write access to the exact repository and required actions.
- [ ] Contract tests, change reviews, versioning, deprecation, and rollback are in place.
- [ ] Playbook exists for compromised shared pipelines along with an inventory of affected callers.

## 20. Records to Retain for Auditing

For each invocation of a shared or cross-repository pipeline, retain:

1. **Caller:** platform, organization/project, repository ID, workflow ID/revision, run ID/attempt, trigger, and source commit.
2. **Callee:** repository, workflow path, revision/commit SHA, contract version, owner, and executing job/step.
3. **Trust decision:** caller allowlist, identity claims, issuer/audience/subject, policy revision, and verification result.
4. **Permissions:** token scopes, sanitized secret references, roles, resources, and validity period.
5. **Inputs/outputs:** schema version, non-sensitive values, validation result, output references, and artifact ID/digest.
6. **Execution:** runner ID/pool/image digest, network policy, job result, and retries.
7. **Artifacts/evidence:** digest, provenance, SBOM, signature, scan report, and registry location.
8. **Approval/deploy:** approver, environment, decision record, deployment ID, and runtime digest.
9. **Change/incident:** callee version changes, caller migrations, exceptions, credential rotations, and related incidents.

Review whenever adding new callers, changing workflow revisions, expanding secrets/permissions, switching runners, or altering artifact transfer methods. Shared pipelines are only safe when caller and callee maintain clear boundaries, mutually verify each other, validate exchanged data, and back every special privilege with an owner and audit evidence.
