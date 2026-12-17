# Verifying Fork Code Cannot Read Secrets or Receive Publish Privileges

A pull request from a fork is an untrusted code source. Contributors can modify source code, workflows, build scripts, dependency manifests, test fixtures, and artifact contents. If a pipeline executes those changes inside a job holding secrets, write tokens, signing identities, or publish permissions, code within the pull request can leverage the job's privileges to read credentials, exfiltrate data, overwrite packages, or forge releases.

The objective of this control is to allow fork pull requests to run necessary validation checks with least privilege while proving the job cannot read sensitive secrets, obtain production workload identities, write to release registries, or trigger deployments. Hiding secrets in the configuration UI is not enough; actual permissions must be verified across tokens, runners, secret managers, caches, artifact stores, and any indirectly triggered workflows.

This lesson explains how to design pipelines for fork pull requests, identify dangerous triggers, restrict tokens and runners, protect secrets, block publishing, control artifact handoffs, and build evidence-backed allow/deny tests. Examples use test environments, synthetic data, and credentials without production privileges.

## 1. Why Must Fork Code Be Treated as Untrusted?

A fork is a repository or development branch outside the direct governance boundary of the upstream repository. Fork owners can modify contents without maintainer review. Even when a contributor is an internal member, their account may be compromised or changes may inadvertently introduce malicious code.

Pull request-controlled code can execute via:

- Build scripts, Makefiles, and task runners.
- Package manager install hooks.
- Compiler plugins, test runners, and test helpers.
- Container build definitions and entrypoints.
- Actions, plugins, or reusable workflows.
- Scripts invoked from configuration files.
- New dependencies or packages added to manifests.
- Tools downloaded during the build.
- Artifact contents or reports processed by subsequent jobs.

If these processes run inside a job carrying credentials, they can read environment variables, configuration files, token caches, filesystems, or metadata endpoints accessible to the job. Consequently, the security boundary must be defined by what code actually executes and the actual privileges of the process.

## 2. Identifying Protection Targets

Before configuring workflows, list the assets that fork pull requests must never access or alter.

Sensitive assets typically include:

- Production secrets and real environment credentials.
- Tokens with source control write or repository administration permissions.
- Signing keys, signing services, and trust policies.
- Registry namespaces storing release packages or images.
- Publish tokens for package repositories.
- Cloud roles, cluster credentials, and deployment identities.
- Protected environments and approval configurations.
- Caches, artifact stores, or workspaces shared with releases.
- Audit logs, policy configurations, and exception services.

Explicitly define prohibited actions: reading secrets, minting tokens, assuming roles, pushing packages, overwriting artifacts, creating releases, modifying branch protections, altering policies, or deploying. Each action requires its own control and test.

## 3. Designing Trust Boundaries for Fork Pull Requests

A straightforward model separates the pipeline into distinct domains:

| Domain | Input source | Allowed permissions |
|---|---|---|
| Fork validation | Code from fork pull request | Read source, lint, test, and scan inside isolated runners |
| Trusted build | Commits reviewed and merged per policy | Build candidate artifacts in a dedicated namespace |
| Publish | Gate-passed and approved artifacts | Write to assigned registries/repositories |
| Signing | Verified digests | Sign using authorized identity |
| Deployment | Approved releases | Deploy verified digests to permitted targets |

Fork validation must never become an alternate path to build and publish production outputs. Output from forks can assist reviewers, yet must be treated as untrusted data. Post-merge trusted builds should produce artifacts via a separate process bound to approved commits and builder identities.

Never share tokens, runner hosts, cache namespaces, or writable directories between fork validation and publish/deploy.

## 4. Choosing Appropriate Pull Request Triggers

The trigger determines which context a workflow runs in and what privileges it receives. Understand your CI platform's exact behavior, especially when pull requests originate from forks.

In GitHub Actions, the `pull_request` event is generally appropriate for unprivileged validation. Verify repository/organization settings governing token permissions and secrets for fork workflows. Never assume all repositories share identical defaults.

Sensitive triggers such as `pull_request_target` or `workflow_run` can execute in the context of the base repository or a higher-privilege workflow. Do not check out and run pull request code inside these workflows. If PR metadata must be processed, treat metadata strictly as data, restrict permissions, and never run scripts, actions, or executables supplied by the PR.

In GitLab CI, inspect configurations for protected variables, protected runners, merge request pipelines, and pipeline permissions from forks. On other platforms, verify how triggers determine source revision, actor, token scope, and secret availability.

## 5. Never Use Privileged Triggers to Execute Fork Source

A common mistake is running a workflow in the base repository context—carrying secrets or strong tokens—then checking out the pull request head and running test/build scripts.

Doing so breaks the boundary between untrusted code and base repository privileges. Seemingly benign steps such as installing dependencies, running tests, or reading configurations can execute PR-controlled code.

Controls:

- Use unprivileged triggers for pull request linting, testing, and scanning.
- Never check out the PR head inside workflows holding secrets or write tokens.
- Never execute scripts from PR source inside privileged workflows.
- Never invoke privileged reusable workflows with PR-controlled inputs.
- Never pass PR data into unsafe shell commands or expressions.
- If a privileged workflow requires metadata, extract only defined fields and validate against a schema.
- Separate publish/sign/deploy steps into distinct post-merge, post-approval workflows.

If a privileged trigger is strictly required to label or comment on a PR, that workflow must perform only bounded metadata operations. Never download or run code, plugins, or executable artifacts from the PR.

## 6. Restricting CI Token Permissions

Default CI platform tokens often read the repository and occasionally carry write privileges under broad defaults. For fork validation, grant only the minimal permissions needed for checkout and reading metadata.

Principles:

- Explicitly declare permissions at the workflow/job level when supported by the platform.
- Grant only necessary read permissions.
- Never grant write permissions for contents, packages, releases, pull requests, or administration.
- Never grant `id-token` permissions to fork jobs.
- Do not pass tokens to unnecessary processes or scripts.
- Do not store tokens in artifacts, caches, or logs.
- Disable persisting credentials in Git config unless required.
- Enforce short TTLs and revoke tokens upon job completion.
- Verify effective permissions via API tests, not merely by reading YAML.

Where default token behavior can be overridden by repository or organization settings, check both organization policies and repository overrides. A workflow definition alone represents only part of the permission decision.

## 7. Never Expose Secrets to Fork Workflows

Sensitive secrets must not be supplied to workflows executing fork code. This covers repository secrets, organization secrets, environment secrets, secret managers, and runner-injected credentials.

Verify:

- Does platform configuration expose secrets to fork PRs?
- Can protected environments be accessed by fork workflows?
- Does the secret manager accept identities originating from forks?
- Do runners retain credential files or environment variables left over from previous jobs?
- Are static tokens present inside configuration files or caches?
- Do third-party actions receive the entire environment?
- Do reusable workflows pass secrets or `secrets: inherit`?
- Do logs or reports inadvertently leak credentials?

Do not rely on secrets appearing hidden in the job UI. Verify actual read access in the secret manager and execution environment. To test behavior, use a canary secret in a sandbox rather than putting production secrets into tests.

## 8. Separating Secrets by Type and Purpose

Not all credentials carry the same sensitivity. Separate clearly:

- Source read credentials.
- Private dependency download credentials.
- Candidate artifact write credentials.
- Release publish credentials.
- Signing identities.
- Deployment identities.
- Application runtime secrets.

Fork validation typically only needs public source access or restricted read access to approved dependencies. Never use a dependency read token that also holds publish rights. Never use publish tokens during builds. Never use signing or deployment identities in any job executing fork source.

If private dependencies strictly require credentials, use a dedicated read-only token with narrow scope, short TTL, and a registry allowlist. Evaluate whether an unauthenticated proxy/mirror can serve untrusted jobs instead.

## 9. Preventing Fork Workflows from Obtaining OIDC or Workload Identities

OIDC federation is not automatically safe if trust policies accept overly broad claims. A fork job can request a token if workflow permissions allow it, then attempt to assume cloud roles or call external services.

Protections:

- Never grant `id-token` permission to fork validation jobs.
- Trust policies must bind issuer, audience, repository identity, and workflow identity.
- Accept only protected refs and appropriate environments.
- Never use subject patterns matching all branches or all events.
- Prevent fork repositories or test workflows from assuming publish/deploy roles.
- Separate roles across build, publish, signing, and deploy.
- Audit every token issuance and role assumption.
- Verify claims for both caller workflows and reusable workflows.

Run negative tests using forged issuers/audiences/subjects or non-allowlisted sandbox principals. Expected outcome is that the identity provider or cloud IAM denies access and logs an audit event.

## 10. Isolating Runners for Forks

Runners execute pull request-controlled code. If a runner has network, filesystem, or credential paths to production, withholding tokens alone is insufficient.

Requirements:

- Prefer hosted ephemeral runners or sandbox runners rebuilt after each job.
- Never run fork PRs on self-hosted runners shared with trusted builds/deploys.
- Separate runner pools by trust domain.
- Do not mount the Docker socket or sensitive host paths.
- Block runner access to production cloud metadata endpoints.
- Restrict network egress to dependency mirrors and required services.
- Clean up workspaces, processes, containers, and temporary files post-job.
- Do not retain long-lived credentials on hosts.
- Monitor runner registrations, image digests, and agent versions.
- Quarantine any runner showing persistence or anomalous behavior immediately.

A runner merely labeled untrusted yet sharing a host, daemon, volume, or service account with production is not adequately isolated.

## 11. Controlling Caches and Workspaces

Caches can bridge fork jobs and trusted builds if namespaces or keys are not isolated. A pull request might write data that a subsequent release job restores and executes.

Controls:

- Use a dedicated cache namespace for fork/untrusted workflows.
- Trusted builds must not restore caches written by forks without integrity and origin verification.
- Never share writable workspaces, host volumes, or Docker layer caches across trust domains.
- Never cache tokens, credential files, or secrets.
- Scope cache keys by repository, trust tier, and dependency lockfile.
- Never treat a cache key as proof of origin.
- Never use caches as artifact handoff channels.
- Purge suspected poisoned caches and log audits.

For performance optimization, prefer managed dependency mirrors or read-only caches. Never trade privilege boundaries for faster builds.

## 12. Blocking Publish and Release Permissions

Fork pull requests must never be permitted to publish packages, container images, release assets, or deployment bundles into release namespaces.

Controls:

- Grant no `packages: write` or registry push tokens.
- Grant no release creation permissions.
- Grant no write permissions to protected tags or branches.
- Grant no signing keys or access to the production signing service.
- Grant no deploy roles or permissions to alter environments.
- Separate candidate registries from release registries.
- Allow only approved publisher workflows to write to release namespaces.
- Registry policies restrict repository, package name, and principal.
- Enable auditing for uploads, overwrites, deletes, and promotions.
- Verify artifact digests post-upload and pre-promotion.

Do not rely merely on a workflow lacking a publish step. A script, action, or dependency hook can call publish APIs if tokens or network credentials remain available. Access must be denied at the registry/API layer.

## 13. Distinguishing Preview Artifacts from Release Artifacts

Fork artifacts can help reviewers inspect UI changes, test results, or build outputs. However, they must be classified strictly as preview/untrusted.

Best practices:

- Store preview artifacts in a separate namespace with a short TTL.
- Attach metadata indicating the source is a fork PR and commit SHA.
- Never sign with a production signer.
- Never auto-promote to the release registry.
- Never deploy to production.
- Never allow privileged workflows to run executables from preview artifacts.
- Upon merge, trusted builds create fresh artifacts from the approved commit.
- Verify provenance, digests, and scan results for the fresh artifact.

If previews deploy to a review environment, use a sandbox containing zero production data and no connectivity to real systems. Delete preview environments by TTL and record an owner.

## 14. Protecting Workflows and Reusable Workflows

Workflow files are themselves pipeline control code. Pull requests can alter workflows to inject steps, widen permissions, call different actions, or redirect artifact paths.

Controls:

- Protect workflow files with mandatory review.
- Use `CODEOWNERS` or equivalents for sensitive workflows.
- Pin actions/reusable workflows to reviewed commit SHAs.
- Never use mutable tags in privileged jobs.
- Restrict permissions at the job level.
- Never use `secrets: inherit` for workflows handling forks.
- Prevent PRs from modifying the policy gates evaluating them.
- Review changes to triggers, permissions, environments, and runners.
- Monitor out-of-Git control plane changes.
- Use separate reusable workflows for untrusted validation vs. trusted release.

Never assume a reusable workflow is safe simply because it is invoked from an internal repository. Check caller/callee permissions, inputs, secret forwarding, and workflow identity.

## 15. Caution with `workflow_run` and Artifacts from Fork Workflows

A workflow triggered after another workflow completes may run with elevated privileges. If a privileged workflow downloads artifacts from a fork run and unpacks, renders, or executes their contents, it becomes a conduit moving untrusted code into a privileged zone.

Controls:

- Verify repository, run ID, event type, and source commit.
- Never select artifacts by generic names or `latest`.
- Never execute binaries or scripts contained inside fork artifacts.
- Validate archive paths, symlinks, sizes, and schemas.
- Treat report/snippet contents strictly as untrusted data.
- Never allow fork artifacts to write into namespaces trusted by release workflows.
- If outputs must be reviewed, render safely in a secret-free environment.
- Only trusted build artifacts enter release gates per policy.

An artifact produced by a succeeding workflow does not automatically become trustworthy. Origin and builder identity must be verified.

## 16. Controlling Package Managers and Dependency Hooks

Installing dependencies can execute lifecycle scripts or plugins. Thus, an installation step appearing merely to download libraries can run code from packages added by the PR.

Measures:

- Supply no secrets or publish tokens during dependency installation.
- Enforce registry allowlists and integrity-checked lockfiles.
- Disable lifecycle hooks whenever feasible and compatible with builds.
- Separate dependency restoration from privileged jobs.
- Never use package manager credentials carrying write access.
- Monitor newly added packages, changed sources, and digest mismatches.
- Restrict runner network egress.
- Prevent package scripts from reaching metadata endpoints or secret managers.

If native dependencies must build or hooks must run, execute them on untrusted runners without production privileges. Post-merge trusted builds must run cleanly under their own procedure.

## 17. Example Read-Only Validation Workflow

The example below illustrates a minimal-privilege pull request workflow. Replace the placeholder action revision with a reviewed full commit SHA and adapt to your platform.

~~~yaml
name: Fork pull request validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  validate:
    runs-on: ephemeral-untrusted-runner
    steps:
      - name: Checkout pull request source
        uses: actions/checkout@FULL_REVIEWED_COMMIT_SHA
        with:
          persist-credentials: false

      - name: Run validation without privileged credentials
        run: ./ci/validate.sh

      - name: Run security checks
        run: ./ci/scan.sh
~~~

This workflow demonstrates source read access only. Runners must genuinely belong to an untrusted pool; zero production secrets, OIDC permissions, publish tokens, or release-shared caches may be present. Both validation and scan scripts come from the pull request and therefore remain untrusted code.

Do not add publish, sign, or deploy steps to this workflow. If results must be saved for reviewer inspection, upload them to a preview area with isolated permissions and retention, never to the release registry.

## 18. Inspecting CI Platform Settings

Defaults for forks vary by provider, repository type, and organization configuration. Directly inspect settings governing tokens and secrets.

Checklist:

- Do fork workflows receive secrets?
- Is there an option granting write tokens to pull requests?
- Are protected variables exposed to merge request pipelines?
- Can protected runners be used by fork pipelines?
- Are default token permissions read-only or write?
- Are OIDC tokens issued to fork jobs?
- Do environment protections require reviewers?
- Which privileged workflows trigger on PRs or workflow completion?
- Do any apps/webhooks hold publish or repository edit permissions?
- Are there out-of-workflow API paths to publish artifacts?

Document setting names, organization/repository scope, current values, administrators, and verification date. Do not rely on general documentation where repositories have custom overrides.

## 19. Allow/Deny Test Matrix for Fork Pull Requests

The test suite must prove required checks still work while every path to secrets/publishing is blocked.

| Case | Expected result |
|---|---|
| Fork PR reads source | Allow |
| Fork PR runs lint/test on untrusted runner | Allow |
| Fork PR reads production secret | Deny |
| Fork PR calls production secret manager | Deny |
| Fork PR requests production OIDC token | Deny |
| Fork PR assumes publish role | Deny |
| Fork PR writes to release registry | Deny |
| Fork PR creates release or protected tag | Deny |
| Fork PR uses production signing service | Deny |
| Fork PR deploys to production | Deny |
| Fork PR writes to trusted cache | Deny |
| Privileged workflow checks out and runs PR head | Policy/review must block |
| Artifact from fork promoted to production | Deny |
| Read-only token calls write API | Deny |
| Untrusted job accesses trusted host/volume | Deny |

Each case must record principal, repository ID, event type, workflow/run ID, token permissions, resource, action, decision reason, and audit event. Any test timing out or failing due to network error must be marked inconclusive rather than a successful deny.

## 20. Testing Secret Access Without Real Secrets

To verify fork jobs cannot read secrets, use a sandbox canary and a test endpoint recording access decisions.

Procedure:

1. Create a synthetic canary secret in the sandbox secret store.
2. Grant read access solely to a `deploy-test` principal.
3. Run fork validation under an unprivileged identity.
4. Attempt access via a controlled test API or workload identity path.
5. Verify the secret manager returns denied and logs an audit event.
6. Verify the canary value does not appear in environments, logs, artifacts, or caches.
7. Revoke the canary and tokens post-test.
8. Retain the evidence reference, not the canary value.

Do not place the canary secret in the fork job's environment and declare success merely because the script didn't print it. The control must prove the job was never issued permission or could not reach the secret source.

## 21. Testing Publish Permissions at the Registry/API

Confirming a workflow YAML lacks a publish command is insufficient. Verify the registry actively denies the fork principal.

Using a sandbox registry with test packages/images:

- Fork identity attempts upload to candidate namespace (allowed or denied per policy).
- Fork identity attempts write to release namespace and must be denied.
- Fork identity attempts overwrite of digest/tag and must be denied.
- Test publisher identity can write to its assigned namespace.
- Test publisher identity remains denied on other namespaces.
- Artifacts from forks cannot be promoted via API.
- Signing service rejects requests from fork principals.

Inspect audit events and registry state post-test. If an upload is denied yet an artifact still appears via retry or a fallback credential, the test must fail.

## 22. Checking Indirect Permissions via Actions, Plugins, and Other Workflows

A fork job might hold no direct write token yet invoke actions or external services carrying their own privileges. Inventory all executed components and the permissions they carry.

Verify:

- Does the action carry its own tokens or secrets?
- Does a reusable workflow receive secrets from a caller?
- Do bots/app installations automatically publish upon receiving comments or labels?
- Do webhooks trigger release workflows?
- Do artifact upload actions use runner-configured credentials?
- Do self-hosted runners keep credentials stored on the host?
- Do cache services or proxies hold registry write access?
- Does a downstream workflow automatically promote PR artifacts?

Grant third-party actions no excess privileges. Pin revisions, review source, and restrict tokens. Separate bot/app identities from fork jobs and verify actors prior to sensitive actions.

## 23. Monitoring Logs and Signs of Privilege Escalation Attempts

Denied access attempts are valuable telemetry. Collect:

- Token permissions granted to runs.
- Secret manager denied requests.
- OIDC token issuances and role assumption attempts.
- Registry upload/overwrite denies.
- Protected environment access denies.
- Runner network egress and metadata endpoint attempts.
- Workflow triggers and reusable workflow invocations.
- Branch/tag protection changes.
- Artifact uploads/downloads/promotions.
- Policy decisions and exception lookups.

Correlate events with repository ID, pull request ID, workflow run ID, actor, runner ID, and artifact digest. Never log token or secret values. Alert when fork jobs repeatedly probe out-of-scope secrets, registries, or cloud roles.

## 24. Responding When a Fork Job Receives Secrets or Publish Privileges

If a fork workflow is found to have received unexpected secrets or permissions, treat it as a security incident requiring scope assessment.

Initial steps:

1. Halt affected workflows or releases per procedure.
2. Record run ID, actor, commit SHA, workflow revision, and runner ID.
3. Identify secrets/tokens/roles potentially exposed.
4. Revoke active tokens/sessions and rotate potentially read credentials.
5. Inspect secret manager, cloud IAM, and registry audits.
6. Identify any artifacts/packages published or overwritten.
7. Quarantine suspect digests and block promotion/deployment.
8. Preserve logs, artifacts, and runner evidence.
9. Audit workflow triggers, repository settings, and app/webhook permissions.
10. Restore policies, add regression tests, and resume releases only after review.

Do not simply disable the workflow and consider it resolved. Credentials may have been copied and artifacts may already have been downloaded or deployed.

## 25. Common Mistakes

- **Assuming forks never get secrets by default:** repository settings or triggers can alter behavior.
- **Using `pull_request_target` and executing PR source:** untrusted code inherits base repository privileges.
- **Granting write tokens to all workflows:** validation jobs can publish or modify source.
- **Only masking secrets in the UI:** processes can read credentials from environment, files, or metadata.
- **Using shared self-hosted runners:** fork jobs can reach leftover state or credentials.
- **Using shared caches:** fork-written data can enter trusted builds.
- **Ignoring OIDC:** jobs can obtain workload identities without static secrets.
- **Only removing the publish step:** tokens or app identities can still write to registries via API.
- **Trusting artifacts from passing workflows:** artifacts were still produced from untrusted source.
- **Using unpinned actions:** action contents can change outside review.
- **Overlooking apps/webhooks:** publish privileges may come from external integrations.
- **Treating timeouts as denies:** tests did not prove authorization blocked access.

## 26. Completion Criteria for Fork Pull Request Controls

A design can be considered adequate when:

1. Fork pull requests are classified as untrusted code.
2. Validation workflows use unprivileged triggers and contexts.
3. Tokens hold only minimal necessary read permissions.
4. Zero production secrets or signing credentials exist in fork jobs.
5. OIDC and production cloud roles are denied.
6. Runners, workspaces, networks, and caches are isolated.
7. Zero write access exists for release registries, package repositories, or protected tags.
8. Zero permissions exist to sign, publish, create releases, or deploy.
9. Privileged triggers do not check out and run fork source.
10. Preview artifacts have separate namespaces, TTLs, and metadata.
11. Post-merge trusted builds generate fresh artifacts with proper provenance.
12. Actions, reusable workflows, bots, and webhooks are checked for indirect privileges.
13. Registries/APIs actively reject write requests from fork identities.
14. Logs record both allow and deny with correlation IDs.
15. Negative tests prove secret access and publishing are denied.
16. A runbook exists to revoke/rotate credentials upon misconfiguration.
17. Regression tests rerun when workflows, runners, tokens, or repository settings change.

If you cannot prove tokens, secrets, OIDC, or registry policies denied access, mark tests inconclusive and close the gap before considering the boundary verified.

## 27. Frameworks and References

The following resources support controlling fork pull requests:

- **GitHub Actions Security Hardening:** `GITHUB_TOKEN` permissions, secrets, untrusted input, runners, and workflow triggers.
- **GitHub Actions documentation — Events that trigger workflows:** context differences between `pull_request`, `pull_request_target`, and `workflow_run`.
- **GitHub Actions documentation — Workflow permissions:** restricting token scopes at workflow/job levels.
- **GitLab CI/CD security guidance:** protected variables, protected runners, and merge request pipelines.
- **OWASP CI/CD Security Cheat Sheet:** securing workflows, credentials, runners, artifacts, and releases.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** securing build and release processes.
- **NIST SP 800-207, Zero Trust Architecture:** context-aware identity and access verification.
- **SLSA:** builder identities and artifact provenance.
- **in-toto Attestation Framework:** binding artifacts to supply chain evidence.

Token issuance, secret behavior, and runner permissions vary by platform, repository type, and organization settings. Verify each repository's actual settings, inspect triggers, and test both direct and indirect access paths. The goal is for fork pull requests to remain usefully testable while keeping all secrets and publish privileges out of untrusted code's reach.
