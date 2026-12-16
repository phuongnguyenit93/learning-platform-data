# Managing Secrets and Access Permissions by Event Type

CI/CD pipelines are typically triggered by diverse events: pull requests, pushes to the main branch, tag creation, releases, scheduled runs, manual triggers, or completion of another workflow. Each event carries a different trust level and purpose. A pull request may contain code contributed by an external author; a release tag may be created from a reviewed commit; a production deployment requires higher privileges than routine tests. If every event receives the same secrets and write permissions, untrusted code changes can exfiltrate credentials or perform actions beyond their intended scope.

**Event-based secret and permission management** means designing the pipeline so each job receives only the minimum credentials, tokens, and permissions needed after verifying the trigger source, ref, actor, environment, and trust level of the executed code. Secrets must be stored in a secret store, granted in narrow scopes with appropriate lifetimes, masked from logs, and revoked when no longer needed.

In the **VALIDATION_TESTING_EXECUTION_AND_MAINTENANCE** module, this directly governs how tests and releases are organized: tests from pull requests run with restricted permissions; publish or deploy jobs run only from protected sources; test-environment credentials are separated from production; and audit evidence records which job used which permissions without exposing secret values.

## 1. Why Must Permissions Depend on Event Type?

A single pipeline can run on the same repository while performing vastly different tasks:

- Pull requests check out code, build, and run tests to give contributors fast feedback.
- Pushes to the main branch run regressions and may produce internal artifacts.
- Release tags sign, publish packages, or create releases.
- Deployments require access to cloud accounts or clusters.
- Nightly schedules may access test data, sandboxes, or reporting services.
- Manual workflows may replay tests, trigger releases, or run migrations.
- Workflows triggered by another workflow may ingest artifacts produced by untrusted code.

If a token with source write, publish, and production credentials is granted to every job, any code or action running in the pipeline can exploit those permissions. When a job executes code from a pull request, build scripts or tests can read environment variables, call APIs, or exfiltrate data externally.

Treat permissions as part of test run design:

1. Identify which event triggers the job.
2. Identify who can create the event and modify the associated code/ref.
3. Identify which source the job checks out or executes code from.
4. Identify the resources the job genuinely needs to access.
5. Grant permissions in the smallest scope and shortest duration.
6. Transition to privileged jobs only across a verifiable trust boundary.

An event name alone does not make code trustworthy. For example, a branch push could come from a compromised account; a manual workflow might still run on an unauthorized ref. Always evaluate the event, ref, actor, protection rules, and executed code source together.

## 2. Distinguishing Secrets, Tokens, and Access Permissions

Credentials in a pipeline have different properties and lifecycles:

| Type | Examples | Appropriate Management |
|---|---|---|
| Repository token | Token to read source or download private dependencies | Read-only scope, short lifetime, granted only to jobs that need it |
| Publish credential | Token to push packages to a registry | Granted only to publish jobs after verifying release origin |
| Deployment credential | Credential to access cloud or cluster | Prefer OIDC/federation and per-environment roles |
| Signing key | Key to sign artifacts, images, or releases | Use a signing service/HSM or dedicated secret scope, restricting callers |
| Test credential | Sandbox account/password/API key | Separate from production, least privilege, synthetic data |
| Database credential | User/password or connection secret | Dedicated test account, scoped to schema/database |
| Platform token | Token issued by CI to the workflow | Declare explicit per-job permissions |
| Short-lived credential | Token exchanged via OIDC or a secret broker | Short TTL, bound audience and subject |

A **secret** is a confidential value such as a password, API key, private key, or token. A **permission** describes what actions an identity may perform. A token is a secret, yet its scope determines where it can read, write, or deploy. Masking a token's value in logs does not reduce the token's privileges.

Never use one all-purpose credential for everything. Separate source-read tokens, publish tokens, test credentials, and deployment roles so compromising one job does not automatically grant full pipeline privileges.

## 3. Foundational Principles

**Least privilege:** each job receives only the permissions needed for its task. Lint/test jobs typically only need to read source and fetch dependencies; publish jobs need registry write access; deploy jobs need target-environment access.

**Default deny:** never grant secrets or write permissions by default across all events. If the event/ref/actor does not match policy, privileged jobs must not run.

**Short-lived access:** prefer short-lived runtime tokens over long-lived static keys. Where static secrets are unavoidable, restrict scope, lifetime, and usage locations.

**Separation of duties:** build/test, approval, and deployment can belong to distinct jobs or environments. The author of a change should not necessarily self-approve production.

**Explicit trust boundaries:** artifacts, caches, outputs, and code from untrusted workflows must be treated as untrusted data when crossing into higher-privilege workflows.

**Auditability:** log event name, ref, actor, run ID, job, environment, permission set, and identity used—never log secret values.

**No secrets in source:** never commit credentials into code, fixtures, Dockerfiles, workflow YAML, command lines, or artifacts.

## 4. Event-Based Trust Matrix

The table below serves as a starting point. Final policy must account for event creator permissions, branch/tag protections, and the exact code a job will execute.

| Event | Default Trust Level | Secrets to Grant | Typically Appropriate Permissions |
|---|---|---|---|
| Pull request from fork | Untrusted | Never grant repository/environment secrets | Read source, sandbox build/test, read-only platform token |
| Pull request from same-repo branch | Evaluate by contributor rights and protections | Grant non-sensitive test secrets only if truly needed; avoid publish/deploy secrets | Read-only, no production permissions |
| Push to feature branch | Evaluate push source | Usually none beyond read-only dependency access | Read-only |
| Push to protected main branch | Higher trust after review and protections | Internal secrets needed for artifacts/tests; do not grant production by default | Read-only or required artifact write permissions |
| Protected tag/release | Conditional release event | Signing/publish credentials in release job | Bounded package/release write permissions |
| Schedule | Runs on schedule against configured ref | Test/sandbox secrets needed for scheduled tasks | Read-only or task-specific scope |
| Manual dispatch | Depends on runner, ref, and inputs | Grant only after authorization and environment approval if required | Scoped to permitted task |
| Workflow completion (`workflow_run`) | May carry artifacts from lower-trust workflow | Never trust upstream artifacts or code; grant minimal permissions after validation | Privileged actions must be isolated and strictly verified |
| Deployment environment | Governed by protection rules and approvals | Secrets belonging solely to target environment | Permissions to deploy to that exact environment |
| Reusable workflow | Depends on caller and passed secrets | Pass each needed secret explicitly | Limit caller/callee permissions per job |
| Dependabot/security bot PR | Treat as untrusted source | Never grant standard release secrets | Read-only, isolated tests |

"Higher trust" does not mean absolute safety. Branch protections, required reviews, status checks, `CODEOWNERS`, tag protections, and repository admin permissions are all part of the trust decision.

## 5. Pull Requests from Forks

Fork pull requests are a critical boundary because submitters can modify workflows, build scripts, tests, dependency manifests, or executed source code. In GitHub Actions, for `pull_request` events from forks, repository secrets are withheld by default and `GITHUB_TOKEN` is restricted to read-only permissions. Preserve this safeguard.

Appropriate strategy:

- Run lint, unit tests, and builds without secrets.
- Use synthetic fixtures, mock servers, or test services containing no sensitive data.
- Fetch only public dependencies or use appropriately scoped read-only credentials where supported and strictly required.
- Never publish packages, sign artifacts, or deploy from pull request check jobs.
- Never download and execute PR-generated scripts/artifacts inside high-privilege jobs.
- Keep `GITHUB_TOKEN` minimal, typically `contents: read`.
- Use ephemeral runners or isolated environments if tests execute untrusted code.

Do not attempt to pass secrets into fork PR workflows by copying tokens into inputs, artifacts, caches, comments, or variables. If a test needs a credential, consider provisioning a single-use sandbox credential with zero access to sensitive data or critical resources—and only when provisioning and revocation are safely engineered.

## 6. Pull Requests from Same-Repository Branches

PRs from same-repository branches may receive secrets depending on platform configuration and actor rights. However, code living in the same repository is not automatically trustworthy. A contributor could edit `pom.xml`, Gradle tasks, npm scripts, test fixtures, Dockerfiles, or workflows to read environment variables and exfiltrate secrets.

When a repository has contributors with varying permission levels:

- Treat PR code as untrusted until reviewed and merged into a protected branch.
- Do not expose publish/deploy/signing secrets to jobs executing PR code.
- Separate PR verification from release or deployment jobs.
- Enforce `CODEOWNERS`/mandatory reviews on workflows, build scripts, and security-sensitive configurations.
- Restrict who can edit repository secrets, environments, and runner configurations.
- Avoid running untrusted PRs on long-lived self-hosted runners with internal network access.

If integration tests on internal PRs require a sandbox secret, issue a dedicated credential with tightly restricted permissions, fake data, low quotas, and fast revocation. Run the job on an isolated runner—never reuse a machine holding production credentials.

## 7. Risks of `pull_request_target`

In GitHub Actions, `pull_request_target` runs the workflow in the context of the base branch and can access repository permissions and secrets. This helps with PR management tasks like labeling or commenting, yet becomes dangerous if the workflow checks out or executes code from the PR head.

Do not do the following in a privileged `pull_request_target` job:

- Check out the pull request commit and run its tests/builds/scripts.
- Execute artifacts or scripts produced by the PR.
- Install dependencies from an untrusted manifest and run lifecycle scripts with secrets present.
- Expose secrets in an environment readable by PR code.
- Use PR-controlled outputs as shell commands, paths, or action names without validation.

If PR metadata operations are needed, keep the job minimal, never check out PR code, and call only required APIs with least privilege. To test PR code, use `pull_request` with restricted permissions and no sensitive secrets.

## 8. Pushes to Main and Protected Branches

Pushes to the main branch typically trigger regression suites, artifact builds, or release preparation. Certain internal permissions may be granted once protection rules ensure changes passed review and required checks.

Controls to enforce:

- Block direct pushes when team workflow mandates pull request reviews.
- Enforce required status checks and reviews from appropriate owners.
- Apply `CODEOWNERS` to workflows, deploy scripts, Dockerfiles, and credential configurations.
- Restrict who can bypass branch protection.
- Use read-only tokens for regressions if tests only read source/dependencies.
- Grant artifact/package write permissions only to jobs publishing internally.
- Never grant production secrets across the entire workflow merely because the event is a push to `main`.

A protected branch lowers risk but does not replace per-job permissions. For example, a coverage job needs no deploy credentials; a release-artifact build job may need a signing identity without needing repository write access.

## 9. Tags and Releases

Release tags typically trigger package publishing, artifact signing, release notes generation, or deployment. Because these actions carry side effects, validate tag patterns and source commits.

Measures:

- Permit only tags matching conventions, such as `vMAJOR.MINOR.PATCH`.
- Protect tag patterns so only release managers or authorized processes can create/delete tags.
- Verify the tag points to a commit on a reviewed/merged branch.
- Verify the artifact is built from the intended commit/tag.
- Grant package write permissions only inside the publish job.
- Use a dedicated signing service or identity for artifact signing.
- Require environment approvals for production releases/deployments.
- Record digest, provenance, commit SHA, and tag in release metadata.

Never trust a tag name alone. Anyone permitted to create tags can point a tag at an arbitrary commit if tags are unprotected. Release jobs should verify ref, commit, and protection policy.

## 10. Schedules and Manual Workflows

### Schedule

Scheduled workflows typically run on the default branch or a platform-defined ref. They may use secrets to test sandboxes, run nightly regressions, or collect reports. Ensure you:

- Grant secrets only to jobs that actually call the required service.
- Use test accounts and synthetic data.
- Set quotas/rate limits and timeouts.
- Verify the workflow's branch/ref and run status.
- Never let scheduled jobs use production credentials merely because they run off-hours.
- Revoke temporary credentials and clean up resources afterward.

### Manual Dispatch

Manual workflows must validate the initiator, ref, inputs, and environment. Never let free-form inputs choose endpoints, shell commands, roles, or secret names.

- Restrict who can dispatch privileged workflows.
- Validate inputs against an allowlist.
- Restrict allowed refs, such as the main branch or protected tags.
- Use environment approvals for staging/production.
- Separate read-only operations, test replays, and deployments into distinct jobs/permissions.
- Log the actor, ref, normalized inputs, and approval metadata to audit logs.

User-supplied inputs remain untrusted data. Never interpolate inputs directly into shell commands; pass them via environment variables or validated files and use safe APIs.

## 11. `workflow_run` and Artifact Boundaries

`workflow_run` triggers a workflow after another workflow completes. The downstream workflow may carry higher privileges or secrets absent from the upstream workflow. Exercise caution: artifacts from a PR workflow can contain executables, symlinks, scripts, malicious filenames, or payloads crafted to exploit downstream processing.

Principles:

- Never check out or execute PR code in a privileged workflow.
- Never run scripts extracted directly from upstream artifacts.
- Verify the source workflow, source event, repository, ref, commit SHA, and run ID.
- Treat artifacts as untrusted data: enforce size limits, validate file paths, file types, and contents.
- Never extract artifacts into directories containing executables or privileged configs used by subsequent jobs.
- Pass only required data through a defined schema; reconstruct new artifacts from validated data if needed.
- Keep permissions and secrets of the downstream workflow minimal.

If the goal is simply posting test results, the downstream workflow should parse the report strictly as data and call APIs with minimal permissions. Never turn an artifact into executable code inside publish/deploy jobs.

## 12. Dependabot and Automated Bots

Bot-opened PRs can still alter dependencies, lockfiles, and scripts executed during builds. Never assume bots are inherently more trustworthy than human contributors.

- Apply secret restrictions similar to fork PRs.
- Never grant publish/deploy credentials to bot PR test jobs.
- Review major dependency bumps or changes to build plugins/lifecycle scripts.
- Use dependency review, lockfile validation, and vulnerability scanning.
- Grant bots only the permissions required to open PRs or bump dependencies.
- Separate auto-merge workflows from release workflows.

If credentials are needed to download private packages, use a proxy/cache or read-only credential scoped strictly to the required packages; never use tokens with registry publish or admin rights.

## 13. Reusable Workflows and Passing Secrets

Reusable workflows standardize build, test, publish, and deploy across repositories. However, passing all secrets from caller to callee weakens permission boundaries.

Prefer:

- Explicitly declaring which secrets the child workflow requires.
- Passing named secrets individually instead of `secrets: inherit` unless truly necessary.
- Restricting `permissions` in both the caller and the jobs inside the reusable workflow.
- Verifying caller repository/ref if the workflow is meant only for specific callers.
- Pinning external reusable workflows by reviewed commit SHA.
- Never letting a child workflow select a production environment from untrusted inputs.
- Never returning secrets via job outputs; job outputs can be logged or propagated.

`secrets: inherit` is convenient but can over-provision privileges. Before using it, enumerate every secret that could be inherited and audit all code/actions in the child workflow.

## 14. Granting Secrets at the Narrowest Scope

CI/CD secret stores typically support organization, repository, environment, project, or pipeline scopes. Broader scopes expand the blast radius of jobs able to access a secret.

| Scope | Reach | When Appropriate |
|---|---|---|
| Organization/group | Multiple repositories or projects | Truly shared secrets with strict policy and governance |
| Repository/project | Single repository/project | Project-specific credentials |
| Environment | One environment such as staging/production | Environment-specific deploy credentials or operations |
| Job | Single specific job if supported | Credentials needed for only one phase |
| Step/task | Single specific step | Minimizes window and number of processes able to read the secret |

Choose the narrowest scope possible. Do not put a production token at organization scope if only one repository deploys. Do not put a publish token at workflow-level `env` if only one publish step needs it.

In GitHub Actions, environment secrets are available only to jobs referencing that environment after its protection rules pass. This isolates staging and production credentials while binding approvals to the exact job.

## 15. Passing Secrets to Processes Without Exposing Them

When a script requires a secret, inject it only into the specific step or task that needs it:

~~~yaml
- name: Publish package
  env:
    REGISTRY_TOKEN: ${{ secrets.REGISTRY_PUBLISH_TOKEN }}
  run: ./ci/publish-package.sh
~~~

This illustrates step-level scoping. The script reads `REGISTRY_TOKEN` from its environment to authenticate. Do not print the variable, enable shell tracing like `set -x` during steps holding secrets, or dump the full environment on error.

Avoid interpolating secrets directly into command strings:

~~~yaml
# Avoid: secret is interpolated directly into command text.
run: publish-tool --token "${{ secrets.REGISTRY_PUBLISH_TOKEN }}"
~~~

Passing via environment reduces shell expression misinterpretation risks, though the environment remains readable by child processes of that step. Therefore, execute only reviewed scripts/actions in steps holding secrets; never invoke pull request code or untrusted dependency scripts in the same process scope.

Never place secrets in:

- `echo`, debug output, stack traces, or test reports.
- Command-line arguments visible in process listings.
- Docker build arguments or image layers.
- Long-lived artifacts, caches, test fixtures, or generated configs.
- URL query strings, commit messages, or issue/PR comments.
- Files uploaded for other jobs without explicit protection mechanisms.

If a credential file is required, create a temporary file with restricted permissions, exclude it from artifact uploads, and delete it in teardown. Use platform secret mounts or credential providers where available.

## 16. Log Masking Does Not Replace Access Control

CI platforms typically mask registered secrets in logs. Some platforms allow registering dynamic values for masking. This mitigates accidental leakage—it is not a security boundary.

Masking can fail when:

- Secrets are encoded, chunked, transformed, or concatenated.
- Values appear inside artifact files, caches, screenshots, or third-party tool outputs.
- Scripts transmit data over the network.
- Secrets flow through outputs or external processes outside the masking scope.
- Logs are exported to systems outside CI.

Never use masking as an excuse to print credentials. Never include secrets in test assertion messages or exception text. When a secret is exposed, revoke/rotate it immediately per incident policy; deleting logs does not invalidate leaked credentials.

## 17. Preferring OIDC and Short-Lived Credentials

OpenID Connect (OIDC) allows a workflow to obtain an identity token from the CI provider and exchange it for short-lived credentials from cloud or federation-capable services. This reduces the need to store long-lived cloud access keys in secret stores.

General flow:

1. The job is granted permission to request an OIDC token.
2. CI issues a token containing claims describing repository, ref, workflow, environment, actor, and audience per provider.
3. The job presents the token to the cloud/service identity provider.
4. The trust policy validates claims and decides whether to issue temporary credentials.
5. Credentials carry a short TTL and restricted role.
6. Credentials expire after the configured lifetime or are revoked per provider capabilities.

OIDC does not automatically make workflows secure. If an untrusted job can request tokens and the trust policy accepts overly broad identities, that job can obtain credentials too. Grant OIDC permissions only to required jobs and constrain trust policies by repository, branch/tag, workflow, environment, and audience.

In GitHub Actions, `id-token: write` allows a job to request an OIDC token; it does not directly grant cloud write access. Actual privileges depend on the trust relationship and role granted by the cloud provider. Avoid broad subject wildcards whenever tighter bindings are possible.

## 18. Constraining OIDC Trust Policies

Trust policies should verify at least the attributes relevant to the use case:

- Exact repository/organization.
- Permitted ref, e.g., release branch or protected tag.
- Required environment if using deployment environments.
- Workflow or reusable workflow identity if supported by provider claims.
- Audience matching the receiving service.
- Actor or repository owner if required by policy.
- Unexpired token with valid issuer/signature.

Illustrative principle:

~~~text
Allow deploy role only when:
  repository == "org/product"
  ref == "refs/heads/main"
  environment == "production"
  audience == "cloud-deploy"
~~~

This is pseudocode describing conditions, not a specific cloud provider's trust policy syntax. Use syntax and claims supported by your provider; providers differ in subject/audience mappings.

Never grant a production role based solely on repository name if any branch, tag, or workflow in that repository can request tokens. Always verify protected refs and workflows/environments.

## 19. `GITHUB_TOKEN` and Per-Job Permissions

GitHub Actions issues `GITHUB_TOKEN` for repository interactions. Its permissions follow workflow/job configuration. Declare permissions explicitly rather than relying on repository or organization defaults.

Example job needing only source checkout:

~~~yaml
permissions:
  contents: read
~~~

A package-publishing job may additionally need package write access:

~~~yaml
permissions:
  contents: read
  packages: write
~~~

A job requesting an OIDC token may need:

~~~yaml
permissions:
  contents: read
  id-token: write
~~~

When `permissions` is declared, unlisted permissions are denied under GitHub Actions rules. Therefore, each job must enumerate only the permissions it actually requires rather than copying broad permissions everywhere.

Common permission examples:

| Permission | When Needed |
|---|---|
| `contents: read` | Check out or read the repository |
| `contents: write` | Create/update releases or write repository content if genuinely required |
| `packages: write` | Publish packages to GitHub Packages |
| `pull-requests: write` | Comment on, label, or update PRs |
| `checks: write` | Create/update check runs when needed |
| `deployments: write` | Create deployment records per workflow |
| `id-token: write` | Request OIDC tokens |

Never grant `write-all` or repository admin rights to routine test jobs. If an action requires extra permissions, check its documentation and source code, then grant only those permissions on the job invoking it.

## 20. Environment Protections and Per-Environment Secrets

Deployment environments bind access, secrets, and approval conditions to the target environment. For example, you might have `test`, `staging`, and `production`, each with separate credentials and policies.

| Environment | Secrets/Identity | Appropriate Protections |
|---|---|---|
| Test | Sandbox accounts/API keys, test database | No production access; synthetic data; automatic cleanup |
| Staging | Staging deploy credentials, integration tests | Permitted branches only; approvals if needed |
| Production | Production deploy role, signing identity | Required reviewers, branch/tag restrictions, audit and rollback plan |

In GitHub Actions, a job declaring `environment: production` pauses until protection rules are satisfied; environment secrets are supplied strictly under environment rules. Configure allowed branches/tags and required reviewers according to release policy.

Never reuse a single `DEPLOY_TOKEN` across all environments when separate roles can be issued. Staging credentials must never access production; production credentials must never be used in regression or pull request tests.

## 21. Separating Untrusted-Code Validation from Privileged Workflows

A common architecture divides the pipeline into stages with clear trust boundaries:

1. **PR validation:** runs lint/build/unit tests, read-only permissions, no sensitive secrets.
2. **Protected-branch CI:** runs regressions and builds internal artifacts with task-scoped permissions.
3. **Release preparation:** verifies tag/commit, generates provenance, and signs artifacts with a dedicated identity.
4. **Deployment:** enforces environment protections and short-lived credentials per target environment.

Artifacts crossing between stages require provenance and integrity. Privileged jobs must never run scripts packaged by PR jobs. When deploying artifacts, build from verified commits, record digests, and validate digests before publishing or deploying.

Never let PR jobs write into caches consumed as executable inputs by trusted release jobs. Caches can be poisoned if keys/scopes allow untrusted code to write data later restored and executed by privileged jobs. Partition cache keys by trust level, avoid restoring untrusted PR caches in privileged jobs, and never store secrets in caches.

## 22. GitHub Actions Example: Separating PR Validation and Tag Publishing

The example below shows two jobs with different permissions. The validation job only reads source; the publish job runs only on version tag pushes and uses its own environment and permissions.

~~~yaml
name: Validate and publish

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]
    tags: ['v*']

permissions: {}

jobs:
  validate:
    if: >-
      github.event_name == 'pull_request' ||
      (github.event_name == 'push' && github.ref == 'refs/heads/main')
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
      - name: Run tests
        run: ./ci/test.sh

  publish:
    if: >-
      github.event_name == 'push' &&
      startsWith(github.ref, 'refs/tags/v')
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
      - name: Authenticate to registry
        uses: <REVIEWED_REGISTRY_OIDC_ACTION>@<REVIEWED_FULL_COMMIT_SHA>
      - name: Publish package
        run: ./ci/publish-package.sh
~~~

Replace placeholder SHAs and actions with reviewed commit SHAs of real actions. This structural template should be augmented with verification that tags point to accepted commits and environment protection rules. If the registry supports OIDC, the publish job should exchange its OIDC identity for a short-lived token; otherwise, inject the publish secret only into the publish step via an environment secret.

The `validate` job never receives `packages: write` or `id-token: write`. The `publish` job never runs on pull requests. Setting empty `permissions: {}` at workflow level forces explicit permission grants per job. Verify repository syntax and policies before adopting this template.

## 23. Example: Using a Secret in a Single Release Step

If a registry lacks OIDC support and requires a static token, store the secret in the `production` environment and map it solely into the publish step:

~~~yaml
publish:
  if: github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v')
  environment: production
  permissions:
    contents: read
  steps:
    - uses: actions/checkout@<REVIEWED_FULL_COMMIT_SHA>
    - name: Publish package
      env:
        REGISTRY_TOKEN: ${{ secrets.REGISTRY_PUBLISH_TOKEN }}
      run: ./ci/publish-package.sh
~~~

Do not place `REGISTRY_TOKEN` at workflow scope. The publish script must be reviewed, must never download and execute PR scripts, must not dump the environment, and must not write the token into artifact files. After use, rotate the token per policy or migrate to short-lived credentials when supported.

## 24. Preventing Command Injection from Inputs and Expressions

Event payloads and workflow inputs can hold user-controlled data: titles, branch names, PR bodies, labels, comments, or dispatch inputs. Interpolating this data directly into shell scripts enables command injection.

Avoid:

~~~yaml
# Unsafe if title contains shell syntax.
run: echo "PR title: ${{ github.event.pull_request.title }}"
~~~

Prefer passing through environment variables and treating values as data:

~~~yaml
- name: Print PR title safely
  env:
    PR_TITLE: ${{ github.event.pull_request.title }}
  run: printf '%s\n' "$PR_TITLE"
~~~

Even when passed via environment variables, never execute that value as a command, path, or expression without validation. Avoid `eval`, dynamic shell interpolation, and running scripts named by inputs. For paths, normalize and verify they stay inside the intended workspace.

## 25. Pinning Actions and Controlling Code Running Alongside Secrets

Third-party actions can read environment variables and tokens granted to a job. If an action changes or its tag moves, the job may run unreviewed code.

Practices:

- Pin external actions to reviewed full commit SHAs instead of mutable tags.
- Monitor security advisories and update SHAs under change control.
- Prefer minimal, well-sourced, actively maintained actions.
- Inspect permissions and secrets requested by each action.
- Never pass secrets to an action merely for convenience if it does not need them.
- Isolate actions requiring write or OIDC privileges into separate jobs.
- Review workflow/action changes with the same rigor as application code.

Any action executing inside a job with secrets can typically read those secrets via process environment or granted APIs. Thus, SHA pinning mitigates source tampering but does not replace code review and least privilege.

## 26. Runners Are Also a Security Boundary

Self-hosted runners may have internal network access, shared filesystems, credential caches, or access to other hosts. Running untrusted PR code on long-lived runners lets that code probe leftover resources from prior jobs or reach internal systems.

Controls:

- Use ephemeral runners for untrusted jobs or ensure full workspace resets.
- Separate runner pools for PRs, internal builds, and production deployments.
- Never execute PR code on runners holding production credentials or network admin access.
- Clean workspaces, processes, containers, browser profiles, and credential caches between jobs.
- Restrict egress/network access according to test requirements.
- Run jobs as non-administrative users.
- Never mount the Docker socket or host filesystem into untrusted jobs unnecessarily.
- Track runner images, patch levels, and toolchain versions.

Containers alone do not enforce a strict security boundary if given privileged mode, host mounts, or runtime control sockets. Evaluate both runner host privileges and granted mounts/networks.

## 27. Separating Test Secrets from Production Secrets

Tests should use credentials and data suited to test environments:

- Dedicated test accounts with zero permissions on real customer data.
- Payment/email/SMS sandboxes or mock sinks.
- Dedicated databases containing synthetic or sanitized data.
- Read-only tokens for package/dependency registries when only downloads are needed.
- Test secrets with low quotas and short TTLs.
- Never reuse production signing keys or deploy tokens in test suites.

If tests must validate production permissions, verify policies/configurations via unit/contract tests or non-mutating verification checks. Any production smoke tests must be purpose-built, read-only or approved safe operations, scoped with narrow credentials, and fully audited.

## 28. Rotation, Revocation, and Incident Response

Secrets require managed lifecycles, not one-time creation left forever:

1. Create secrets in a secret manager/CI store with a clear owner and purpose.
2. Assign the narrowest repository/environment/job scope.
3. Configure expirations or rotation schedules if supported.
4. Audit usage, actors, workflows, and target resources.
5. Rotate on schedule or upon personnel/permission changes.
6. Revoke immediately upon suspected exposure or when a job no longer needs access.
7. Verify the old credential stops working.
8. Update consumers and record audit metadata without logging secret values.

When a secret appears in logs/artifacts:

- Revoke/rotate the credential first.
- Identify affected workflows, runs, jobs, and potentially accessed resources.
- Inspect audit logs across registries, clouds, and repositories.
- Revoke associated sessions/tokens if applicable.
- Delete or restrict access to affected artifacts/logs per incident policy.
- Fix the root cause and add secret scanning.
- Rerun the pipeline after verifying the new credential and scope.

Deleting logs does not invalidate leaked tokens. Prioritize credential revocation and activity assessment.

## 29. Secret Scanning and Protecting Artifacts/Caches

Secret scanning should run on repositories, commits, PRs, and relevant artifacts. It catches credential-like strings, though it does not replace proper permission design.

Useful checks:

- Pre-merge and scheduled secret scanning.
- Push protection where supported by the platform.
- Scanning container image layers and generated configs.
- Checking artifacts/reports for environment dumps or credentials.
- Never caching directories holding `.env` files, credential files, or cloud configs.
- Partitioning caches by trust level and ref.
- Never letting privileged workflows execute files fetched from caches written by untrusted PRs.
- Limiting retention and download permissions for artifacts holding secret-adjacent metadata.

Test artifacts may contain internal URLs, account aliases, test data, or sensitive stack traces. Redact and control artifact access even when raw secret values are absent.

## 30. Auditing Event Permissions During Code Review

When reviewing workflows, inspect more than top-level `permissions`. Review every job and step:

1. Which events can trigger the job?
2. Which refs/branches/tags are permitted?
3. Which actors can trigger the event or dispatch the workflow?
4. Which commit does the job check out, and does it run PR/artifact code?
5. What permissions does the token carry? Are any write rights unnecessary?
6. Which secrets are reachable at workflow/job/environment/step levels?
7. Are external actions SHA-pinned and reviewed?
8. Does the runner have internal network access, persistent workspaces, or credential caches?
9. Are artifacts/caches from other jobs trusted and executed?
10. Are approvals, audits, TTLs, rotation, and cleanup in place?

A workflow may declare narrow file-level permissions yet invoke a reusable workflow or action that expands permissions or receives inherited caller secrets. Reviews must trace the full call chain.

## 31. Example Matrix for a Multi-Event Pipeline

| Job | Permitted Event/Ref | Secrets | Permissions | Protection Conditions |
|---|---|---|---|---|
| Lint and unit tests | Pull requests, branch pushes | No secrets needed | `contents: read` | Isolated runner, never runs with production credentials |
| Sandbox integration tests | Main branch or authorized internal PRs | Dedicated sandbox credentials | Read-only token and minimal API rights | Test accounts, quotas, test environment, no production access |
| Nightly regression | Schedule on default branch | Test/report secrets if needed | Read-only and reporting scope | Ref verification, timeouts, cleanup |
| Build artifact | Push to protected main branch | Usually none, or dependency read token only | `contents: read` | Built from reviewed commits |
| Publish package | Protected tag/release | Publish token or OIDC role | `packages: write`, optionally `id-token: write` | Tag protection, digest/provenance, environment approval |
| Deploy staging | Main/release branch per policy | Staging role | OIDC and staging deploy permissions | Environment rules and audit |
| Deploy production | Approved release | Short-lived production role | OIDC and required deploy scope | Required reviewers, allowed refs, change approval |
| Comment PR results | PR from supported source | Platform-dependent, no secrets needed | `pull-requests: write` | Job handles metadata only; never runs PR code with write permissions |

Adapt this matrix to your CI platform, repository visibility, runner types, and organizational policy. If a job has no clear reason to access a secret or write permission, remove it.

## 32. Anti-Patterns to Avoid

- **One secret set for all events:** PR code can access publish/deploy credentials.
- **Granting `write-all` to the whole workflow:** widens blast radius if an action or script is compromised.
- **Putting production secrets into integration tests:** tests can cause side effects in live systems.
- **Using `pull_request_target` and checking out/executing PR head:** executes untrusted code in a privileged context.
- **Using `workflow_run` and running scripts from upstream artifacts:** artifacts may originate from lower-trust workflows.
- **Defaulting to `secrets: inherit`:** exposes more secrets than the callee needs.
- **Using mutable action tags:** workflows may execute code different from what was reviewed.
- **Using long-lived self-hosted runners for untrusted PRs:** host state or network access can be exploited.
- **Printing secrets to debug:** masking may miss transformed variants and artifacts.
- **Putting secrets in command lines, Docker build args, or caches:** widens leakage surface.
- **Trusting branch/tag names without checking protections:** refs may be created or moved by unauthorized actors.
- **Letting manual inputs choose shell commands/secret names:** opens injection paths or targets the wrong environment.
- **Not rotating after incidents:** leaked credentials remain usable.
- **Deleting logs without revoking tokens:** fails to stop ongoing access.

## 33. Event-Based Secret and Permission Checklist

**Events and Trust Boundaries**

- [ ] Enumerate events, refs, actors, and code sources executed by every job.
- [ ] Treat pull requests, forks, and Dependabot PRs as untrusted code.
- [ ] `pull_request_target` never checks out or executes PR code.
- [ ] `workflow_run` never executes artifacts/scripts from lower-trust workflows.
- [ ] Tags, releases, and manual dispatches verify refs, actors, and protections.

**Secrets and Permissions**

- [ ] Every job declares least-privilege permissions; test jobs are normally read-only.
- [ ] Secrets are scoped by repository/environment/job/step.
- [ ] Publish, signing, test, and production credentials are separated.
- [ ] OIDC/short-lived credentials with strict trust policies are preferred.
- [ ] All secrets are not passed blindly via reusable workflows.
- [ ] Secrets are never printed or placed in command lines, caches, artifacts, or image layers.

**Runners, Artifacts, and Operations**

- [ ] Runners for untrusted code are isolated and reset between jobs.
- [ ] External actions/reusable workflows are pinned by reviewed SHA.
- [ ] Artifacts/caches are segregated by trust level and validated before use.
- [ ] Production environments enforce approvals and allowed refs.
- [ ] Secrets have owners, TTLs/rotation, and revocation workflows.
- [ ] Secret scanning and audit logs are appropriately enabled.
- [ ] During cleanup/incidents, collect evidence safely then revoke/rotate as needed.

Managing secrets and permissions by event type lets pipelines fulfill their roles without handing high privileges to every job. Treat PR code, artifacts, and event inputs as untrusted until verified; scope permissions and secrets per job, prefer short-lived credentials, protect environments and runners, and maintain audit logs without storing secret values. When validation, publishing, and deployment boundaries are cleanly separated, test suites can run broadly in CI/CD without creating a path from routine check jobs to release or production resources.
