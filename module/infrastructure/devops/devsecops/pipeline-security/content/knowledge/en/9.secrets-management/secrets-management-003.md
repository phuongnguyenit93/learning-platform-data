# Provisioning Secrets Only to the Step or Job That Actually Needs Them

Secrets in a CI/CD pipeline often carry permissions to access repositories, package registries, cloud platforms, clusters, signing systems, or deployment environments. If a secret is provisioned at too broad a scope, every script and action running within that scope may gain the opportunity to read or use the credential, including steps that do not need it. A test job altered by code from a pull request could expose a registry token if that token is injected into the entire job solely for a later publish step.

Within **DEVSECOPS_PIPELINE_SECURITY**, the principle to apply is **provisioning secrets only to the step or job that actually needs them**. Every secret requires an owner, purpose, resource scope, lifetime, and authorized identities. Provisioning permissions closer to the point of use makes it easier to limit impact, audit, and revoke. However, step-level scoping is only meaningful when the platform genuinely isolates step environments; if steps share processes, workspaces, or runners, residual data access risks must be evaluated and splitting into separate jobs considered.

## 1. Identify Who and Which Step Actually Needs a Secret

Before configuring secrets, map needs per task in the pipeline. Do not start from the question "which secrets does the workflow need?"—determine what each step must do, which resources it accesses, and under which identity.

For example, a release pipeline may include:

- **Validate:** lint, unit tests, static analysis, and formatting checks. Usually needs only source code and public dependencies; does not need production secrets.
- **Dependency fetch:** download private packages. Needs only read credentials for the exact registry/package and only during download.
- **Build:** compile and produce artifacts. Usually does not need cloud or deploy credentials; if private dependencies are needed, separate the fetch step or grant narrowly scoped read credentials.
- **Sign:** sign artifacts or generate attestations. Needs only permission to call a signing service or use a key through a protected mechanism.
- **Publish:** push artifacts to a registry. Needs only write permissions to the specific repository/package.
- **Deploy staging:** update the staging environment only. Needs only staging deployment permissions and related runtime secrets.
- **Deploy production:** deploy approved releases. Receives production permissions only after satisfying branch, artifact, security gate, and approval conditions.

| Task | Typical Need | Secret/Permission to Provision |
|---|---|---|
| Lint and unit tests | Read code, run check tools | Provision no secrets; use synthetic test data |
| Secret and dependency scanning | Read diff, lockfiles, package metadata | No production secrets; read-only registry credential only if strictly necessary |
| Download private dependencies | Read a specific registry or package | Read-only token, small scope, short lifetime |
| Build and packaging | Read code and build tools, write workspace | No deploy permissions; avoid long-lived credentials |
| Artifact signing | Send digest to signing service | Workload identity with permission only to sign allowed objects |
| Artifact publishing | Push packages/images to target registry | Write permissions for the exact repository/package, without delete or registry admin rights if unneeded |
| Deploy staging | Update staging resources | Staging role and staging environment secrets |
| Deploy production | Update approved production resources | Narrow production role, issued post-approval and audited |

A secret should only be attached to a task with a specific justification. If you cannot pinpoint which step needs the secret and which operation uses it, review the design before provisioning.

## 2. Distinguish Workflow, Job, and Step Scopes

CI platforms may offer secrets at multiple scopes: organization, repository, environment, workflow, job, or step. Naming and inheritance mechanics vary, yet the rule is to choose the smallest scope that accomplishes the work.

- **Organization level:** shareable across multiple repositories. Use only when there is a genuine shared need, clear ownership, and restrictions on which repositories may access it.
- **Repository level:** suitable for integrations serving only one repository. This does not automatically mean every workflow should use the secret.
- **Environment level:** bound to staging or production, often combinable with branch rules and approvals. Production secrets must not be granted to jobs running in other environments.
- **Workflow level:** convenient, yet can expose secrets across more jobs than needed. Avoid placing credentials in shared context if only one job uses them.
- **Job level:** restricts secrets to the job whose task requires them. All steps inside a job may be able to access shared environment or workspace, so actions and scripts running in that job still require scrutiny.
- **Step level:** if the platform supports passing secrets specifically to one step, inject the value only into that step. Verify whether steps share processes, files, caches, or workspaces with other steps.

Do not confuse secret storage scope with secret usage scope. A secret stored at the repository level can still be referenced in only one job. Conversely, a secret stored at the environment level could be used by multiple jobs in that environment unless further constrained by policy.

## 3. Separate Jobs by Trust Boundary

Restricting secrets at the step level is helpful, yet separate jobs usually provide a clearer boundary because jobs can have independent runners, workspaces, identities, and permissions. When a pipeline has steps processing untrusted code and release steps holding secrets, split them into independent jobs.

A reference structure:

```yaml
jobs:
  validate:
    permissions:
      source: read
    secrets: none
    steps:
      - checkout-source
      - run-tests
      - run-static-analysis

  build:
    needs: validate
    permissions:
      source: read
    secrets: none
    steps:
      - checkout-reviewed-revision
      - build-artifact
      - calculate-digest

  publish:
    needs: build
    permissions:
      artifact: write
    environment: staging
    secrets:
      registry_token: scoped-read-write-token
    steps:
      - download-artifact-by-digest
      - publish-artifact
```

This is conceptual YAML demonstrating separation; field names and secret syntax vary by CI platform. In real deployments, configure corresponding job permissions and secret injection mechanisms, and verify that artifacts passed between jobs are checked by digest and provenance.

Key points:

- The `validate` job receives no secrets, because code and tests may be controlled by contributors.
- The `build` job only creates artifacts from an accepted revision and holds no deployment permissions.
- The `publish` job receives registry write credentials only when publishing and holds permissions only for the designated target.
- Deploy jobs must be separated by environment, gated by approvals, and given identities with permissions restricted to that environment.
- Artifacts transferred between jobs must be identified by digest; do not trust filenames or tags that can be overwritten.

If the platform shares one runner or workspace between jobs, do not assume data is isolated. Prefer ephemeral runners, fresh workspaces, and explicit artifact download mechanisms. Do not reuse credential files, shell profiles, or working directories from untrusted jobs.

## 4. Provision Secrets Only After Verifying Trigger Sources

The trigger source determines the trust level of code about to run. Pull requests from forks, external webhooks, workflow dispatches with user-supplied inputs, and jobs processing unreviewed branches must be treated as untrusted.

Fundamental rules:

- Do not grant production secrets to jobs checking pull requests from forks.
- Do not let jobs processing unreviewed code hold repository write, official artifact publish, or deployment permissions.
- Provision secrets only after the workflow verifies repository, branch, revision, review status, and required conditions.
- Use protected environments or equivalent mechanisms to require approval before provisioning production secrets.
- Bind OIDC token issuance permissions and trust policies to repository, workflow, branch, and environment; do not rely solely on organization name.
- Verify reusable workflows and third-party actions before permitting them to run in jobs holding secrets.

Pay special attention to workflows whose triggers run in the base repository context yet check out or execute code from untrusted pull requests. Trigger privileges do not make pull request code trustworthy. Do not grant secrets to that job if the checked-out code can read or use the credentials.

## 5. Use Workload Identity and Short-Lived Credentials

When jobs need to access cloud services or platforms supporting federation, prefer workload identity/OIDC instead of storing long-lived keys. A job only needs permission to request an ID token when performing identity exchange; validation or test jobs without that need must not receive it.

Trust policies on the target system should check:

- Exact issuer and valid signature.
- Audience dedicated to the receiving service.
- Subject tied to the specific repository or project.
- Permitted workflows, branches/tags, and environments.
- Token lifetime and additional claims per platform capabilities.

Exchanged credentials need least-privilege permissions and lifetimes suited to the job. Separate roles for reading dependencies, writing artifacts, signing, and deploying. Do not use one broad cloud role across all jobs solely for configuration simplicity.

OIDC is not a reason to issue tokens to every step. An ID token is also a bearer token during its validity window; any process able to read the token can attempt to exchange it. Restrict token request permissions, avoid logging tokens, and never run untrusted code in the same job that has OIDC permissions.

## 6. Restrict Secret Readability Within a Step

Even within a trusted job, only the step needing the secret should receive the value. If the platform allows mapping a secret to a single step's environment, use that scope and invoke fixed tools. Do not place all secrets in global variables or dump the environment.

Conceptual example:

```yaml
steps:
  - name: Validate
    run: run-tests

  - name: Publish
    env:
      REGISTRY_TOKEN: secret-reference-for-this-step
    run: publish-artifact

  - name: Verify result
    run: verify-published-digest
```

This example only illustrates scoping intent; exact secret-passing mechanics depend on the platform. Verify that `REGISTRY_TOKEN` is not exported at the job level and that subsequent steps cannot read it back from processes, temporary files, shell history, or the workspace.

When using secrets:

- Pass via secret injection mechanisms supported by the platform.
- Do not interpolate secrets into command strings, URLs, or log messages.
- Avoid command-line arguments if the OS or tools can expose them in process listings.
- If a temporary file is required, create it with restricted read permissions, use a private directory, and delete it upon completion.
- Do not write secrets to caches, artifacts, packaged config files, or inter-job outputs.
- Disable debug/trace modes that print environment variables or expanded commands.
- Use vetted actions/plugins; code running in the same step may be able to access secrets passed to that step.

Log masking is a secondary control. Secrets that are encoded, split into segments, transformed, or printed in another format may not be masked. Effective protection means reducing the number of processes able to read the secret.

## 7. Isolate Runners and Workspaces

Secret scoping depends not only on CI configuration but also on the execution environment. Long-lived self-hosted runners can retain temporary files, credential helpers, environment variables, background processes, or caches from prior jobs. If untrusted jobs and secret-bearing jobs share a runner, one job can affect the next.

Apply controls:

- Use ephemeral runners or fresh execution environments for sensitive jobs.
- Separate runner pools for untrusted pull requests, trusted builds, and deployments.
- Do not run jobs from forks on runners with internal network access or shared credentials.
- Clean workspaces, temporary home directories, credential helpers, and processes after jobs.
- Restrict mounting the Docker socket, host filesystem, privileged containers, and runner admin rights.
- Restrict network egress so processes holding secrets cannot arbitrarily exfiltrate data.
- Control caches by creation source and trust level; do not allow untrusted jobs to write caches used by trusted release jobs.

If ephemeral runners cannot be used, there must be evidence that the environment is cleaned, credentials are revoked, background processes are stopped, and subsequent jobs cannot access residual data.

## 8. Environment-Specific Secrets and Deployment Approvals

Separate development, staging, and production secrets. A staging credential should have no access to production; a registry read token should have no permission to delete packages or administer the registry.

For production:

1. Only protected release workflows qualify to request credentials.
2. Artifacts must be built from reviewed revisions with valid digests/provenance.
3. Security gates must pass per policy; exceptions require justification and time-bound approval.
4. Protected environments require authorized human approval before secrets or roles are provisioned.
5. Deploy jobs receive permissions only for the production resources requiring changes.
6. Systems record identity, artifact digest, approver, environment, and outcome.

Environment approvals do not replace cloud trust policies or least privilege. If an approved job receives a token capable of accessing the entire cloud account, the impact of a workflow flaw remains too large.

## 9. Managing Shared Secrets and Reusable Workflows

Reusable workflows and actions help standardize processes, yet can broaden secret exposure if callers forward all secrets or reusable workflows are granted broad permissions. Pass only explicitly declared secrets required for the task.

- Do not use mechanisms that forward all secrets if the workflow only needs one or two values.
- Verify the source and revision of reusable workflows; pin to commit SHAs or immutable versions where supported.
- Constrain who can call the workflow and which contexts are allowed to request credentials.
- Do not let third-party actions run before source verification steps in jobs holding secrets.
- Inspect token permissions, environment variables, and filesystem permissions inherited by reusable workflows.
- Maintain owners, review procedures, and evaluation schedules for shared workflows/actions.

Organization-level secrets must be restricted to authorized repositories. The fact that multiple repositories can see a secret does not mean all repositories should use it. Prefer per-repository credentials to enable isolated revocation and limit impact.

## 10. Controlling Secrets in Auxiliary Steps

Often-overlooked steps can still read or expose secrets:

- **Cache:** do not store credential files, home directories, or token helpers in caches; cache keys should not contain secrets.
- **Artifacts:** do not upload the full workspace if it contains secret files; select only files needed for release.
- **Logs and test reports:** strip authentication headers, connection strings, environment variables, and personal data.
- **Debug/diagnostics:** do not dump processes, environments, filesystems, or request bodies in jobs holding secrets.
- **Container builds:** do not put secrets into build contexts, layers, image history, or caches; use secret mounts supported by the build engine.
- **Deploy output:** do not print rendered manifests if they contain secrets; restrict read permissions on deployment logs.
- **Notifications and annotations:** do not put secrets into PR comments, tickets, chats, or workflow summaries.

After each job, review locations that may retain data: workspace, home directory, temporary directory, caches, artifacts, logs, crash dumps, and telemetry systems.

## 11. Scoped Rotation and Revocation

When secrets are provisioned to the right workloads and have clear owners, rotation and revocation cause minimal disruption. Each secret needs a purpose, owner, scope, creation date, lifetime, rotation frequency, and revocation procedure.

- Prefer short-lived credentials to reduce manual rotation needs.
- Create new credentials and verify functionality before migrating workloads, where processes allow.
- Revoke old credentials after cutover; do not keep both active indefinitely.
- When a job or repository no longer needs access, remove its permission rather than just deleting references in the workflow.
- Upon suspected exposure, revoke or rotate immediately, then inspect usage logs and potential copies.
- If a credential is shared across multiple repositories, identify all usage sites before revocation and prioritize splitting the credential post-incident.

Deleting a secret from current files does not remove it from Git history, forks, caches, logs, or artifacts. Credentials that appeared where unauthorized parties could read them must be considered exposed until revoked or replaced.

## 12. Testing and Auditing Secret Scoping

Review configurations periodically and after every change to workflows, runners, actions/plugins, or cloud permissions. For each secret, verify:

1. Does the secret have a clear owner and purpose?
2. Which jobs/steps actually reference the secret?
3. Can other jobs read the value via inherited variables, files, caches, or workspaces?
4. Does the job process untrusted code or third-party actions?
5. Do credential permissions exceed the task or environment scope?
6. Are tokens time-bounded, rotatable, and revocable?
7. Can logs, artifacts, caches, and reports retain the secret?
8. Do audits capture identity, job, secret reference, resource, and action without storing secret values?

Verify using non-sensitive test secrets, confirming unprovisioned jobs cannot read them, and checking that logs/artifacts contain no values. Do not print real secrets to verify masking. Store results as configuration evidence and test outcomes without recording credential values.

## 13. Incident Handling When a Secret Is Exposed

When a secret is suspected of appearing in logs, artifacts, or untrusted jobs:

1. Identify the secret reference, owner, permissions, job, and potentially affected timeframe.
2. Revoke or rotate the credential; invalidate sessions/tokens if supported by the system.
3. Stop workflows or restrict permissions of affected jobs to prevent continued use of the secret.
4. Check audit logs of the secret manager and target resources to determine credential reads/uses.
5. Inspect runners, workspaces, caches, artifacts, image layers, logs, and reports for copies.
6. Restrict read access or remove copies per incident response procedures; preserve necessary evidence.
7. Issue a new credential with a narrower scope, only for required jobs, and verify no similar leak paths exist.
8. Record root cause, impact scope, remediation decisions, and recurrence-prevention actions.

If an untrusted job gained the ability to read a secret, treat the credential as potentially compromised even if logs show no value. Malicious code can exfiltrate secrets over the network without logging them.

## 14. Checklist for Just-Needed Secret Provisioning

- [ ] Secrets are cataloged by task, owner, scope, lifetime, and target system.
- [ ] Lint/test/scan jobs receive no secrets unless there is an approved need.
- [ ] Jobs processing pull requests from forks hold no production secrets, write tokens, or deploy permissions.
- [ ] Secrets are provisioned at the smallest scope supported by the platform: the step or job requiring them.
- [ ] Workflows do not forward all secrets to reusable workflows/actions.
- [ ] Credentials for reading dependencies, writing artifacts, signing, and deploying are separated.
- [ ] OIDC/workload identity and short-lived credentials are preferred.
- [ ] Trust policies constrain issuer, audience, repository, workflow, branch, and environment.
- [ ] Runners/workspaces are isolated and cleaned; caches do not leak data across trust levels.
- [ ] Secrets do not appear in logs, process arguments, artifacts, caches, images, or reports.
- [ ] Production secrets are provisioned only after security gates and environment approvals.
- [ ] Rotation, revocation, auditing, and incident response procedures exist for exposed secrets.
- [ ] Evidence confirms that jobs not needing a secret cannot read or use it.

## 15. Records to Retain for Auditing

For each secret and pipeline, maintain records containing no secret values:

1. **Secret catalog:** reference/name, owner, purpose, storage source, scope, target system, and classification.
2. **Job/step matrix:** which job or step is provisioned, justification, valid triggers, and usage duration.
3. **Effective permissions:** token/role permissions, repository, resource, environment, and credential lifetime.
4. **Isolation evidence:** runner pools, workspaces, cache policies, cleanup, and untrusted code handling.
5. **Verification evidence:** secret scan results, negative access tests, log/artifact checks, and exception approvals.
6. **Lifecycle:** creation date, last rotation, expiration, revocation events, and operators.
7. **Usage events:** workload identity, workflow run ID, secret reference, target resource, and access outcome.

Re-review whenever adding new jobs, actions, reusable workflows, runners, secrets, or environments. Provisioning secrets only to the exact step and job reduces the number of processes able to read credentials, limits impact upon code compromise, and provides clear evidence for CI/CD pipeline audits.
