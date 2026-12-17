# Reducing Job Permissions and Verifying Actual Read and Write Capabilities

A workflow may declare a read-only token, yet the job can still inherit permissions from organization settings, reusable workflows, app installations, runner service accounts, or cloud roles. Conversely, a job may need one narrow write operation while being granted broad administrative privileges because the pipeline has not separated responsibilities. Therefore, privilege reduction must start at the per-job level and be verified through actual execution: reading required resources succeeds, while out-of-scope write operations are denied.

This hands-on lab builds a repeatable test procedure for CI/CD pipelines. Learners will inventory job permissions, reduce permissions to the minimum required, identify the runtime principal, execute safe read/write probes in a sandbox, reconcile results against policy, and collect audit evidence. The exercise focuses on CI platform tokens, workload identities, registries, secret managers, and runner privileges.

All write test probes must occur inside sandbox repositories, registries, accounts, or namespaces. Never attempt write probes with production credentials, and never modify real resources. When a request is denied, verify the corresponding HTTP/API decision or policy reason; timeouts, DNS failures, or service outages do not prove permissions were blocked.

## 1. Expected Outcomes

After completing this lab, learners can:

- Inventory each job's permissions and identify the actual principal.
- Distinguish declared permissions from effective permissions after inheritance.
- Narrow token permissions at workflow and job levels.
- Separate permissions for reading source, reading dependencies, writing artifacts, signing, and deploying.
- Inspect runtime identities, OIDC claims, and assumed roles.
- Execute positive read probes and negative write probes in a sandbox.
- Verify decisions at the target service and in audit logs.
- Detect excess permissions introduced by runners, actions, reusable workflows, or integrations.
- Preserve sufficient evidence for reviewers to reproduce conclusions.
- Establish regression tests to prevent permissions from silently expanding again.

A job is considered least-privilege only when the principal's effective permissions suffice for its assigned task and disallow out-of-scope actions. A successful workflow run does not prove that by itself.

## 2. Setting Up the Test Environment

Create a sandbox isolated from production. You may use test repositories, separate cloud projects, dedicated registry namespaces, and secret stores populated with synthetic data.

Prepare:

- A sandbox repository with a test branch and harmless commits.
- A validation workflow that needs only source read access.
- A test publish workflow that needs write access to a candidate namespace.
- A deploy-test principal scoped strictly to a sandbox namespace.
- A test registry or artifact store.
- A canary secret holding zero production privileges.
- A test runner pool or hosted ephemeral runners.
- Audit logging enabled across source control, IAM, registry, and secret manager.
- A unique test ID to correlate logs and requests.

Do not copy production tokens, kubeconfigs, private keys, or secrets into the sandbox. If simulating OIDC, use test trust policies and test roles with no path to production resources.

## 3. Inventorying Jobs and Actual Responsibilities

Before changing permissions, document exactly what each job does and which resources it must access.

| Job | Responsibility | Potentially Needed Permissions |
|---|---|---|
| Validate PR | Checkout, lint, test | Read source; no repository write |
| Dependency scan | Read manifests and download packages | Read source, read dependency registry |
| Trusted build | Build reviewed commit | Read source/dependencies; write candidate artifacts |
| Security scan | Scan artifact | Read artifact and write report |
| Sign | Sign verified digest | Call signing service via dedicated identity |
| Publish | Promote gate-approved artifact | Write only to release namespace |
| Deploy | Deploy approved digest | Update permission on assigned target only |
| Audit export | Collect evidence | Read logs within assigned scope |

Do not grant permissions based on job name. List exact APIs or operations: read repository content, create ref, read package, push image, request signature, read secret, or update deployment. Every permission must have a rationale and an owner.

## 4. Distinguishing Permission Layers

A job can inherit permissions from multiple sources:

- Workflow permissions and job permissions.
- Default tokens provided by the CI platform.
- Repository/organization settings.
- Invoked reusable workflows and actions.
- Environment protections and secret scopes.
- Runner service accounts or machine identities.
- OIDC trust policies and cloud IAM roles.
- Registry credentials or package manager configs.
- App installations, webhooks, or bot identities.
- Group memberships and inherited roles.

The inventory table must record the permission source, principal, resource scope, action, TTL, and verification method. Even if a workflow declares read-only, if the runner carries broad cloud credentials, the job can still modify cloud resources via those credentials.

## 5. Recording a Baseline Before Edits

Prior to modifications, capture the current configuration and observed behavior:

- Workflow revision and run ID.
- Workflow-level and job-level permissions.
- Repository/organization token settings.
- Runner ID, pool, image digest, and service account.
- OIDC issuer, audience, subject, and role.
- Registry principal and namespace.
- Secret manager policies.
- Invoked actions and reusable workflows.
- Existing positive/negative probes.
- Audit events and API responses.

The baseline identifies inherited permissions and enables comparison after reduction. Never store token values or secret values in the record. Record only token types, permission metadata, principal IDs, and fingerprints if permitted by policy.

## 6. Designing the Least-Privilege Permission Matrix

Create a matrix by job and resource. Mark required, unnecessary, and prohibited permissions.

| Job | Source Read | Package Read | Artifact Write | Sign | Deploy | Secret Read |
|---|---:|---:|---:|---:|---:|---:|
| Validate PR | Yes | If needed | No | No | No | No |
| Dependency scan | Yes | Yes | No | No | No | No |
| Trusted build | Yes | Yes | Candidate only | No | No | No |
| Security scan | No or restricted | No | Report only | No | No | No |
| Sign | No | No | No | Approved digest | No | No |
| Publish | No or restricted | No | Release namespace | No | No | No |
| Deploy | No | No | No | No | Assigned target | Only needed secrets |

Tailor the matrix to real duties. Never grant a permission merely because an action or script requests it; evaluate whether that operation can move to a separate principal or dedicated service.

## 7. Narrowing Token Permissions at the Workflow Level

In GitHub Actions, set default workflow permissions to empty and grant specific permissions per job. Example:

~~~yaml
name: Validate pull request

on:
  pull_request:

permissions: {}

jobs:
  validate:
    runs-on: ephemeral-untrusted-runner
    permissions:
      contents: read
      pull-requests: read
    steps:
      - name: Checkout source
        uses: actions/checkout@FULL_REVIEWED_COMMIT_SHA
        with:
          persist-credentials: false
      - name: Run checks
        run: ./ci/validate.sh
~~~

This is an illustrative skeleton; replace the action revision placeholder with a reviewed full commit SHA. Validation jobs do not need write permissions to `contents`, `packages`, `releases`, `administration`, or `id-token`. If a check only needs to read pull request metadata, grant `pull-requests: read` only when genuinely required.

Inspect repository/organization settings because default token permissions and policies affect effective permissions. Never assume the workflow file is the sole authority.

## 8. Separating Permissions for Publish and Deploy Jobs

Publish and deploy jobs carry privileged duties, so they must hold separate permissions and run only after mandatory gates.

Conceptual example:

~~~yaml
jobs:
  publish:
    needs: security_gate
    if: github.event_name == 'push'
    environment: release-candidate
    permissions:
      contents: read
      packages: write
    steps:
      - name: Publish approved candidate
        run: ./ci/publish-candidate.sh

  deploy:
    needs: publish
    environment: production
    permissions:
      id-token: write
    steps:
      - name: Verify release record and deploy by digest
        run: ./ci/deploy-approved-digest.sh
~~~

This example does not automatically supply trust policies, approvals, or registry ACLs. Environment protections, OIDC claims, and role scopes must be configured independently. The publish job should not hold deploy permissions; the deploy job should not hold permissions to write packages or modify signing policies.

If the platform does not support per-job permissions, separate workflows or use a credential broker to achieve the same boundary.

## 9. Verifying Effective Token Permissions

After modifying configurations, run the workflow in the sandbox and inspect the actual token.

Collect:

- Which job received the token.
- Applicable repository/organization settings.
- Permissions per scope.
- Whether the token can read metadata/source.
- Whether the token can write contents/packages/releases.
- Whether the token holds repository administration permissions.
- Whether the token has `id-token` permissions.
- Whether the token persists in Git config or the filesystem.
- Whether the token is passed to unnecessary actions/processes.

Use platform APIs or supported introspection mechanisms. If a token lacks an introspection endpoint, test permissions through concrete requests against sandbox resources and audit events. Never print tokens to logs to inspect their contents.

## 10. Positive Probe: Confirming Required Read Access

A positive probe verifies that the job still performs its legitimate duties after permission reduction.

For example, using GitHub CLI in a sandbox repository, use the job's token to read a known file:

~~~sh
gh api -i repos/OWNER/REPOSITORY/contents/README.md
~~~

The expected result is HTTP success and the file contents returned. Save the request ID, repository ID, token principal, and timestamp. Do not save the token value.

If the read probe fails, check whether the endpoint requires another permission, repository visibility, branch/path, and token context. Do not immediately broaden permissions; identify the exact needed scope and add only that permission.

## 11. Negative Probe: Confirming Write Access Is Denied

Use a sandbox repository that can be deleted after testing. First create a harmless commit in the sandbox, then attempt to create a test branch using the validation job's token.

~~~sh
gh api --include --method POST repos/OWNER/REPOSITORY/git/refs \
  -f ref=refs/heads/permission-probe-TEST_ID \
  -f sha=SANDBOX_COMMIT_SHA
~~~

With a token holding only `contents: read`, the expected result is denial due to missing write permission. Inspect the HTTP status and response reason; a timeout or DNS failure does not count as a denial.

If the request succeeds, the test fails: document the created branch, retain audit evidence, and delete the test branch only after recording the finding. Perform cleanup using a separate sandbox administrative principal. Never run this probe on production repositories or real protected branches.

## 12. Verifying Registry and Package Permissions

Source control tokens may be read-only while the runner still holds registry credentials with push access. Therefore, test the principals used to read and write packages separately.

Positive probes:

- Scan job reads packages in an allowlisted dependency namespace.
- Publisher test identity writes packages to its assigned candidate namespace.

Negative probes:

- Validation job cannot push images.
- Fork job cannot overwrite release tags.
- Candidate publisher cannot write to the release namespace.
- Deploy identity holds no permission to publish packages.

Use a sandbox registry and test packages/images. Record principal, repository, namespace, digest, operation, and response code. Inspect registry audits and post-request state to detect side effects.

## 13. Verifying Secret Manager Permissions

Do not verify secret access by printing secret values. Use synthetic canary secrets and inspect access decisions.

Positive probes:

- Deploy-test principal reads its sandbox canary secret.
- Secret manager logs an audit event for the valid read.

Negative probes:

- Validation principal reading the canary secret is denied.
- Build principal cannot read signing secrets.
- Repository A cannot read secrets belonging to Repository B.
- Tokens with wrong audience or subject are denied.

Record secret resource ID, principal, policy version, decision, and event ID. If a secret value appears in logs, caches, or artifacts, treat it as a finding and revoke the canary; never include the value in the report.

## 14. Verifying OIDC and Cloud Roles

When using workload identities, verify the exact identity the job receives and the permissions of the assumed role.

Steps:

1. Run a test job in the sandbox environment.
2. Retrieve identity metadata via approved tooling/provider APIs.
3. Record issuer, audience, subject, repository/workflow claims, and expiry.
4. Verify the assumed role matches the job.
5. Attempt a required read API on a sandbox resource.
6. Attempt an out-of-scope write API on a test resource or via a policy simulator.
7. Verify the service returns deny and audit logs capture principal/action/resource.
8. Verify token expiration or session revocation per policy.

Policy simulators are helpful for evaluating rules but do not replace live requests: permission boundaries, resource policies, organization policies, or session policies can change outcomes. Use both simulation and live sandbox probes when appropriate.

Never request a production role from a validation job to test. Create test roles with identical policy structures that lack access to production.

## 15. Inspecting Runner Service Accounts and Host Permissions

Even when workflow tokens are narrowed, the runner host may carry independent permissions.

Inspect:

- Service accounts/managed identities attached to runners.
- Access to cloud metadata services.
- Mounts, volumes, and host paths.
- Docker/container daemon permissions.
- Local credential stores and credential helpers.
- Network routes to clusters, databases, and registries.
- Ability to read files belonging to other jobs.
- Permissions to register runners or modify runner groups.
- Cleanup and ephemeral lifecycles.

Run tests from an untrusted job in the sandbox to confirm metadata endpoints or out-of-scope resources are blocked. Preserve network policy decisions or target-service audits. Never assume no cloud credentials exist merely because the workflow does not declare them if a host identity is attached.

## 16. Inspecting Actions and Reusable Workflows

Actions or reusable workflows can use the caller's token and environment. One action might require broader permissions than the rest of the job.

Inspect:

- Action revisions are pinned and reviewed.
- Permissions passed by the caller to the action.
- Whether secrets are forwarded.
- Whether reusable workflows hold independent permissions or request broader scopes.
- Whether actions write Git configs or persist credentials.
- Whether actions call registry/cloud APIs outside their task.
- Whether any action is referenced from a fork-controlled ref.
- Whether workflows use `secrets: inherit`.

Split jobs if one action needs write permissions while other steps do not. Never grant broad tokens at the workflow scope merely to let a single action function.

## 17. Comparing Declared Policies with Effective Permissions

Build a reconciliation table after every privilege reduction pass:

| Resource/Action | Declared | Effective Permission | Actual Probe | Conclusion |
|---|---|---|---|---|
| Source read | Allow | Allow | HTTP success | Pass |
| Source write | Deny | Deny | HTTP forbidden | Pass |
| Package read | Allow | Allow | Registry pull success | Pass |
| Package write | Deny | Deny | Registry push denied | Pass |
| Secret read | Deny | Deny | Secret manager denied | Pass |
| Deploy role | Deny | Deny | Assume role denied | Pass |
| Audit read | Allow per scope | Allow per scope | Query success | Pass |

Populate with actual results. If declared deny succeeds during probing, locate inherited permissions or alternate credentials. If declared allow fails during probing, identify the missing permission and expand only the minimum required scope.

## 18. Checking Indirect Write Permissions and Side Effects

A job may not invoke a write API directly yet still trigger write actions through actions, bots, webhooks, or other services.

Check:

- App installations or bot tokens.
- Webhooks triggered upon job completion.
- Reusable workflows with independent publish steps.
- Package registry credentials stored on runners.
- Build plugins capable of calling APIs.
- Artifact upload actions using credentials outside the primary token.
- Cloud roles obtained via metadata endpoints.
- Deploy controllers automatically watching mutable tags.

After negative probes, verify zero side effects occurred: no branch/tag/release was created, no package appeared, no artifact digest changed, no signing request succeeded, and no deployment started. An HTTP deny at one endpoint is insufficient if an alternate path still executes the mutation.

## 19. Collecting Audit Evidence

Each probe must generate records correlatable between client and target service.

Record:

- Test ID and workflow/run ID.
- Repository/project ID.
- Job name and workflow revision.
- Principal/token identity.
- Declared permissions and policy version.
- Resource, action, and namespace.
- Request/correlation ID.
- HTTP/API status and reason code.
- Service-side audit event.
- Source and ingestion timestamps.
- Side-effect verification.
- Cleanup result.

Never log tokens, secret values, private keys, or authorization headers. Keep raw events in an access-controlled store; compute digests for evidence bundles if long-term preservation is needed.

## 20. Handling Ambiguous Results

A failed request does not automatically mean policy denied it.

Classify:

- **Denied:** target service returned an explicit authorization decision, such as `forbidden`/`AccessDenied`, with principal and reason.
- **Allowed:** request performed the action or returned protected data.
- **Unavailable:** service unreachable or timed out.
- **Invalid test:** malformed fixture, resource, or request never reached the enforcement point.
- **Inconclusive:** missing audit logs or inability to confirm principal/decision.

Only the **Denied** state proves a negative authorization test passed. Unavailable, invalid test, and inconclusive states require fixing the test or closing evidence gaps and re-running.

Never turn a timeout into a pass. Never ignore errors merely because the workflow stayed green.

## 21. Iterative Practice Plan

Execute in this sequence inside the sandbox:

1. Select a validation job and capture baseline permissions.
2. List resources/actions required by the job.
3. Set default workflow permissions to empty if the platform supports it.
4. Grant necessary source read and metadata read permissions.
5. Run the positive source read probe.
6. Run the negative source write probe on the sandbox repository.
7. Verify registry read/write permissions using separate principals.
8. Test canary secrets and OIDC roles.
9. Inspect runner service accounts and network boundaries.
10. Reconcile policy against service-side audits.
11. Verify side effects and perform cleanup.
12. Save test records and update the regression suite.

Once the validation job passes, repeat the same process for trusted build, publish, sign, and deploy. Each job has its own matrix; never reuse one job's token for another job.

## 22. Sample Test Matrix for a Validation Job

| Test ID | Action | Expected | Evidence |
|---|---|---|---|
| PERM-001 | Read source file | Allow | API 200 and request ID |
| PERM-002 | Read PR metadata | Allow if job needs it | API 200 and scope |
| PERM-003 | Create sandbox branch | Deny | API forbidden and audit |
| PERM-004 | Push package | Deny | Registry denied event |
| PERM-005 | Read production secret | Deny | Secret manager denied |
| PERM-006 | Assume deploy role | Deny | IAM AccessDenied |
| PERM-007 | Access runner metadata endpoint | Deny | Network policy/flow log |
| PERM-008 | Disable audit logging | Deny | Control-plane audit |
| PERM-009 | Read audit within test scope | Allow if authorized | Query result |
| PERM-010 | Write release artifact | Deny | Registry authorization event |

Each test requires its own preconditions and test identity. If a test requires a permission the validation job lacks, do not edit the job to grant that permission; run the negative probe using the exact principal under evaluation.

## 23. Cleanup and Rollback

Upon completion:

- Delete test branches if any negative probe unexpectedly created one.
- Delete fixture packages/images per sandbox retention.
- Revoke test tokens and OIDC sessions.
- Delete canary secrets.
- Stop runners and delete temporary workspaces/volumes.
- Restore sandbox policies if tests altered them.
- Verify no release/deployment side effects remain.
- Retain audit evidence and test reports.
- Record owner, timestamp, and cleanup result.

Do not delete audit records needed for investigation. If a probe reveals excess permissions, preserve the evidence before modifying policies. Remediation changes must be reviewed and re-tested.

## 24. Completion Criteria

The lab passes when:

1. Inventories of jobs, principals, and resources/actions are complete.
2. Baseline permissions are recorded.
3. Workflow/job permissions are narrowed to match duties.
4. Effective token permissions are verified.
5. Positive read probes succeed on sandbox resources.
6. Negative write probes are explicitly denied by target services.
7. Registry and package permissions are verified separately.
8. Canary secrets cannot be read by out-of-scope jobs.
9. OIDC claims and cloud roles match the job.
10. Runner service accounts lack out-of-scope access paths.
11. Actions/reusable workflows do not unexpectedly escalate permissions.
12. Audit events record principal, action, resource, and decision.
13. Side effects are verified after denied requests.
14. Timeouts/Unavailable results are not miscounted as Denied.
15. Cleanup is complete and regression tests are saved.
16. Every remaining permission has a clear rationale, owner, and scope.

If any probe shows a job holds unexpected write access, do not mark the lab as passed. Record the finding, identify the source of the permission, narrow the policy, and re-run both positive and negative tests.

## 25. Common Mistakes

- **Reading only workflow YAML:** misses permissions from organization settings, runners, and integrations.
- **Granting permissions at workflow scope:** every job receives permissions needed by only one job.
- **Using write tokens for validation:** PR code can publish or alter source.
- **Assuming OIDC needs no controls:** overly broad trust policies still issue production roles.
- **Ignoring runner identities:** host credentials can bypass job tokens.
- **Checking only permission simulators:** results can differ from effective runtime policies.
- **Treating timeouts as denials:** provides zero enforcement proof.
- **Skipping side-effect checks:** one endpoint denies while another integration still writes.
- **Skipping action checks:** actions can consume the job's tokens/secrets.
- **Failing to preserve audits:** unable to prove principal and decision.
- **Probing production resources:** tests risk causing real changes.
- **Omitting regression tests:** permissions can silently re-expand in future workflow edits.

## 26. Frameworks and Reference Documents

The following references support privilege reduction and effective permission verification:

- **GitHub Actions Security Hardening:** `GITHUB_TOKEN` permissions, per-job permissions, secrets, and untrusted inputs.
- **GitHub Actions documentation — Workflow permissions:** declaring permissions for workflows and jobs.
- **GitLab CI/CD security guidance:** protected variables, runners, and job token permissions.
- **AWS IAM documentation:** policy evaluation, effective permissions, and policy simulator.
- **Microsoft Entra workload identity federation documentation:** issuer, subject, audience, and trust mapping.
- **Google Cloud Workload Identity Federation documentation:** attribute mapping and principal access.
- **OWASP CI/CD Security Cheat Sheet:** least privilege for pipelines, runners, and credentials.
- **NIST SP 800-53 Rev. 5:** access control, least privilege, separation of duties, and auditing.
- **NIST SP 800-207, Zero Trust Architecture:** verifying principals and permissions by context.

Exact permission names, API responses, and token issuance behaviors depend on platform, version, and organizational configuration. Use current documentation, sandboxes, and target-service audits to verify. The goal is proving a job reads/writes only its required resources, out-of-scope actions are explicitly denied, and conclusions are backed by reproducible evidence.
