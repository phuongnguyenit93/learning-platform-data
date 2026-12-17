# Avoiding Building or Running Untrusted Code in Jobs with Production Privileges

Production deployment jobs often require highly sensitive permissions: obtaining cloud workload identities, accessing clusters, updating services, writing to registries, modifying configurations, or controlling infrastructure. If that same job also checks out source, installs dependencies, runs tests, executes build scripts, or runs contributor-supplied code, every command in the source can inherit the job's privileges. A malicious change in a pull request, package hook, build plugin, or script can read credentials, abuse OIDC tokens, access internal networks, or modify production resources.

The defensive principle is separating code processing from production privileges. Untrusted code can be checked in an isolated job with minimal permissions, but must never run in a job holding production credentials or on a runner able to reach production systems. Deployment jobs receive only immutable artifacts already built and verified, and then execute a controlled set of deployment actions using approved tools.

This lesson focuses on the boundary between build/test and deploy, classifying code sources, issuing credentials, isolating runners, verifying artifacts, and designing production jobs that do not execute repository scripts. The goal is to stop untrusted code from inheriting deploy privileges or becoming a command execution vector in production environments.

## 1. Why Must Production Jobs Never Run Untrusted Code?

In CI/CD, any command executed inside a job can use the privileges held by that job or runner. Command execution does not originate only from explicitly invoked scripts; it can also come from:

- Build scripts, Makefiles, shell scripts, and task runners.
- Package manager lifecycle hooks or install scripts.
- Compiler plugins, build plugins, and code generators.
- Tests, test fixtures, and helper scripts.
- Container build definitions and entrypoints.
- Git hooks or tools downloaded during builds.
- Actions, plugins, or reusable workflows.
- Configuration files that cause tools to invoke external executables or URLs.
- Substituted or compromised dependencies.

If a job holds a production token, cloud role, signing permission, or cluster access, code running inside that job can attempt to use those privileges. Scoping a secret to a single step does not guarantee safety if child processes, other actions, or shells in the same job can access the environment, filesystem, or process context.

Production jobs must be treated as a dedicated privileged zone. Only operations necessary to deploy verified artifacts may run inside this zone.

## 2. Classifying Code Sources by Trust Level

Not every commit in the same repository shares the same trust level. Classify by event origin, review status, and workflow control.

| Source | Default trust level | Appropriate permissions |
|---|---|---|
| Fork pull request | Untrusted | Checkout, test, and scan with minimal read permissions; no production secrets |
| Pull request from internal contributor | Untrusted until reviewed/merged | Run isolated checks; no deploy permissions |
| Feature branch | Untrusted | Build/test without production credentials |
| Protected branch after review | Eligible for trusted build per policy | Build candidates; permissions strictly scoped to need |
| Protected release tag | Controlled release source | Produce release candidates or trigger verified release workflows |
| Approved deploy workflow | Authorized deployment principal | Receive only artifact digests and permitted deployment operations |

An internal account does not automatically make code trustworthy. Accounts can be hijacked; reviewers can miss changes; workflows or dependencies can be modified. Trust boundaries must rest on branch protections, reviews, workflow identities, provenance, and policies—not solely on contributor usernames.

## 3. Identifying All Code Execution Paths in Builds

A job labeled `deploy` can inadvertently execute repository code through many paths. When reviewing workflows, inspect both direct commands and indirect behaviors.

Examples:

- Checking out source and calling a deploy script.
- Running package install or package restore with lifecycle hooks.
- Running pre-deploy tests inside the same job holding credentials.
- Using an action that reads a configuration file and executes its contents.
- Building containers inside a deploy job.
- Running Terraform wrappers or Helm plugins from the repository.
- Executing scripts downloaded from dynamic URLs.
- Invoking a Makefile target whose targets depend on source.
- Reading a config file modified by a pull request to select commands.
- Consuming an artifact containing executables and running them directly without verifying origin.

Controls must be based on actual behavior. A step named `prepare` or `validate` can still run arbitrary code. Identify every spawned process, its inputs, its privileges, and its access to credentials/networks.

## 4. Separating Three Domains: Untrusted Validation, Trusted Build, and Privileged Deploy

A reference architecture divides the pipeline into three domains:

| Domain | Work performed | Credentials and permissions |
|---|---|---|
| Untrusted validation | Lint, test, scan pull requests and forks | No production secrets; minimal read tokens; isolated runners |
| Trusted build | Build from reviewed commits on protected branches | Dependency read access; write candidate artifacts; no production deploy privileges |
| Privileged deployment | Verify artifacts and deploy to environments | Dedicated short-lived workload identity with only required deploy permissions |

Domains may use different workflows or runner pools. Crucially, no job processing untrusted code may simultaneously hold production credentials. Never share workspaces, host caches, daemons, or credentials across domains without genuine isolation boundaries.

Data flowing between domains must traverse an access-controlled artifact store with explicit digests. Never transfer executables via shared caches or host directories writable by untrusted jobs.

## 5. Pull Requests and Forks: Run Checks Only Without Production Privileges

Pull requests can alter source, workflows, build scripts, and dependencies. Therefore, pipelines handling pull requests must be engineered as environments running untrusted code.

Principles:

- Grant no production secrets or signing keys.
- Grant no OIDC roles with production access.
- Issue tokens with only needed permissions, typically source read.
- Do not use self-hosted runners with network or filesystem access to production.
- Do not use caches writable or cross-restorable with releases.
- Do not upload artifacts to namespaces that trusted deploy jobs read automatically.
- Restrict network egress to permitted dependency sources where feasible.
- Never allow pull request outputs to dictate policy or approval.
- Never allow pull requests to edit the workflow gates evaluating them.

Pull request test results help reviewers, yet do not automatically become deployable artifacts. Trusted post-merge builds must produce new artifacts or re-verify artifacts under policies with clear provenance.

## 6. Caution with High-Privilege Workflows Triggered by Pull Requests

Some platforms offer triggers allowing workflows to run in the base repository's context or receive elevated privileges upon pull request events. If such a workflow checks out or executes pull request code, untrusted code runs with the base repository's privileges.

Common risks:

- Privileged workflows fetching source from the pull request ref.
- Actions running scripts from contributor-controlled branches.
- Comment or label events used as inputs without verifying actors.
- Workflows downloading and executing artifacts from untrusted runs.
- Write-scoped tokens or OIDC permissions granted to jobs processing PR-controlled content.
- Workflows using `pull_request_target` or equivalent triggers, checking out PR head, and executing code.

Review triggers, token permissions, checkout refs, artifact sources, and all executed commands. If a privileged workflow must read diffs or pull request metadata, treat data strictly as data—never check out and run PR code. Use separate untrusted workflows for test/build and pass metadata/artifacts only across verified boundaries.

## 7. Do Not Check Out Source in Deploy Jobs Unless Needed

Deploy jobs typically do not need the entire source repository. If manifests or deployment configurations are required, supply them as independently reviewed and managed inputs, or use immutable deployment bundles with provenance.

Avoid patterns such as:

- Checking out a branch and running a deploy script inside the repository.
- Running package installs in a job holding deploy credentials.
- Using source Makefiles or task runners to control production.
- Running plugins declared by the repository in a job holding cloud roles.
- Downloading deployment scripts from unpinned version/digest URLs.

If checking out to read metadata is necessary, avoid executing files from the checkout and restrict filesystem permissions. Better yet, pass the deploy job an artifact digest and verified metadata from a trusted control plane. Deployment tools should be packaged, version/digest-pinned, and operated independently of the source being deployed.

## 8. Do Not Provide Production Secrets to Build, Test, and Dependency Installation

Builds frequently execute numerous code-running components: package hooks, compiler plugins, test helpers, and scripts. These steps must not receive production secrets.

Best practices:

- Never set production tokens at workflow/global scope.
- Issue credentials only to jobs/steps that need them and only when needed.
- Use short-lived tokens with narrow scope.
- Use workload identity instead of static keys where supported.
- Separate dependency read credentials from publish credentials.
- Separate signing identities from build processes.
- Never grant cluster admin or cloud administrator privileges to builds.
- Never embed credentials in build args, image layers, caches, or artifacts.
- Never allow untrusted jobs to access production secret managers.
- Revoke credentials post-job or via short TTLs.

If a build must pull private dependencies, issue a read-only token scoped strictly to that registry for a short duration. Never use tokens with publish or registry admin rights. Never pass credentials via command-line arguments where they can appear in process listings or logs.

## 9. Separating OIDC Roles and Cloud Permissions by Job

OIDC federation reduces the need to store static cloud keys, yet does not automatically guarantee safety. If an untrusted job can request a token with claims accepted by a production role, it can still acquire production privileges.

Constrain trust policies by:

- Exact issuer.
- Cloud provider audience.
- Organization/tenant and repository ID.
- Approved workflow identity or reusable workflow.
- Protected branch/tag.
- Production environment and approval context.
- Subject claims and additional issuer-verified claims.

Only deploy jobs should hold permission to request OIDC tokens when actually required. Build/test jobs must not have permission to mint production tokens. Deploy roles should have permission only to update the exact service, namespace, account, or resource group needed.

Never reuse one role for build, publish, signing, and deploy. Separating principals shrinks impact if one job or action is compromised and makes auditing clearer.

## 10. Isolating Runners and Avoiding Host Reuse Across Trust Domains

Runners are critical security boundaries. An untrusted job can leave behind files, processes, credentials, containers, daemon state, or local caches consumed by the next job.

Measures:

- Use ephemeral runners for untrusted workloads.
- Separate untrusted, trusted build, and production deployment runner pools.
- Never share hosts or user accounts across domains.
- Never mount the Docker socket or sensitive host paths for untrusted jobs.
- Never allow untrusted runners to access production networks.
- Clean workspaces, temporary files, and processes after every job.
- Recreate runners from verified images rather than merely deleting working directories.
- Never store long-lived credentials on runners.
- Restrict metadata services and cloud identity endpoints.
- Monitor runner images, agent versions, and service account permissions.

If self-managed runners are unavoidable, prove isolation at host, network, filesystem, process, and identity levels. Deleting the workspace is insufficient if global caches, daemons, or volumes remain shared.

## 11. Never Use Caches and Workspaces as Privileged Bridges

Caches accelerate builds but can create data pathways between untrusted and privileged jobs. An untrusted job could write caches or files into locations later read by a deploy job.

Controls:

- Separate cache namespaces and backends by trust domain.
- Deploy jobs never restore caches created by PRs/forks.
- Never share workspaces or writable host volumes between jobs.
- Never use caches to store release artifacts.
- Never cache secrets, credential configs, or files containing tokens.
- Verify cache integrity and origin before use.
- Use a dedicated artifact store with digests and provenance to transfer build outputs.
- Never execute files from a cache solely because a key matched.

Deploy jobs should not require build caches. If deployment tools must be fetched, use digest-pinned and independently verified images or binaries.

## 12. Artifacts Must Be Verified Before Entering Privileged Jobs

Separating jobs is insufficient if artifacts produced by untrusted jobs can be deployed directly. Artifacts bridge build and deploy and therefore require identity and evidence.

Before deploying, verify:

- Artifact digest matches authenticated metadata.
- Artifact was created by a trusted workflow/builder.
- Repository and commit fall within permitted bounds.
- Workflow revision and build type are approved.
- Provenance subject matches digest.
- Signature was created by an authorized signer identity.
- SBOMs, vulnerability scans, and license gates pass per policy.
- Artifact has not been revoked or flagged malicious.
- Artifact belongs to the release/run being approved.
- Deployment uses the exact verified digest.

Never use mutable tags as final identifiers. If deploying by name/version, resolve to a digest, verify the digest, and pin that digest in the deployment record.

## 13. Build Once, Promote Immutable Artifacts

A secure model builds the artifact once from a controlled commit and promotes the exact same digest through staging and production. Never rebuild from different sources or dependencies inside deploy jobs.

Benefits:

- Preserves linkage between source, builder, provenance, and artifact.
- Avoids output discrepancies across environments.
- Reduces the amount of code executed in privileged jobs.
- Enables security gates to inspect the exact artifact prior to promotion.
- Supports rollbacks via known digests.

If per-environment configurations differ, inject configuration through controlled deployment mechanisms rather than embedding secrets in artifacts. Configurations also require review, versioning, and auditing. Never run build-time scripts in production jobs to mutate binaries or images after verification.

## 14. Designing Deploy Jobs to Accept Only Verified Data

Deploy jobs should have a narrow mandate:

1. Receive artifact digest and release metadata from a trusted workflow/control plane.
2. Verify signatures, provenance, and policies.
3. Verify environment approval.
4. Obtain pinned and verified deployment tools.
5. Obtain a short-lived workload identity with least privilege.
6. Deploy the exact verified artifact digest.
7. Record deployment results and audits.
8. Revoke or let credentials expire post-operation.

Jobs should not run package installs, builds, tests, code generation, or arbitrary scripts from source. Necessary pre-deploy checks should use independent tools with strict input schemas and without executing artifact contents.

If deployment configuration is needed, accept only schema-permitted fields. Never let artifacts arbitrarily specify cloud accounts, clusters, namespaces, or roles. Destinations must come from protected policy/environment configurations.

## 15. Restricting Deployment Identity Permissions

Production privileges must be limited by resource, action, and time.

| Capability | Permissions to grant |
|---|---|
| Service updates | Assigned service/namespace only |
| Registry reads | Repository containing target artifact only |
| Workload updates | Required resource types and operations only |
| Runtime secret reads | Specific required secret references if truly needed |
| Cloud APIs | Specific actions and resources only |
| OIDC tokens | Deploy-specific audience and role only |
| Approval | Performed externally by authorized people/groups |

Never grant `cluster-admin`, `owner`, or `administrator` solely to simplify workflows. If deploy tools demand broad privileges, split out controllers or service accounts with narrower policies. Credentials must be short-lived, audited, and revocable.

## 16. Separating Signing, Publishing, and Deployment

Building, signing, publishing, and deploying are distinct actions carrying different privilege levels.

- Build jobs create candidate artifacts without production privileges.
- Security gates inspect artifacts, scans, and provenance.
- Signing jobs sign verified digests via a signing service.
- Publish jobs write artifacts to the exact registry namespace.
- Deploy jobs read artifacts by digest and deploy via a separate identity.

Never share one token across all steps. If a build job is compromised, attackers must not be able to sign or deploy. If a publish job is compromised, its permissions must not allow modifying production. If a deploy job suffers an incident, signing keys and registry administration remain independently protected.

Each step must record principal, run ID, artifact digest, and outcome so audits can trace the entire chain.

## 17. Protecting Deployment Configurations and Policies

A deploy job might not run source yet still be steered via configuration. Manifests, Helm values, Terraform plans, workflow inputs, or environment variables can alter destinations and privileges.

Controls:

- Store deployment policies in protected repositories or control planes.
- Review manifest and policy changes via independent approvers.
- Validate schemas and allowlist destinations/resources.
- Pin actions, plugins, charts, and deployment tools.
- Never fetch charts/plugins from dynamic URLs.
- Never allow artifacts to supply commands or shell fragments.
- Never use pull request inputs to select production environments.
- Separate dev/staging/prod configurations and restrict edit permissions.
- Record digests of deployment bundles and policy versions.
- Monitor for drift and out-of-pipeline changes.

When using Terraform, plans must bind to exact source, provider versions, and state context; apply runs only reviewed plans inside protected environments. When using Helm or manifests, apply only checked bundles and avoid running untrusted script hooks inside broad-privilege jobs.

## 18. Controlling Approvals and Production Environments

Production environments require dedicated approval boundaries. Workflows running on protected branches do not automatically replace production approvals when policy requires them.

Verify:

- Environment protection rules and required reviewers.
- Branches/tags permitted to deploy.
- Approvers are not jobs or unauthorized actors.
- Approvals bind to specific artifact digests and releases.
- Approvals invalidate when artifact digests change.
- Emergency deployments follow dedicated procedures with auditing.
- Deployment windows or change records if required by the organization.
- No bypass paths exist via other workflows or direct APIs.

Approvals must bind to the exact artifact being deployed. If the artifact is rebuilt or changes digest after approval, require re-evaluation.

## 19. Workflow Example Separating Build and Deploy

The conceptual example below shows build and deploy as two jobs with distinct permissions. Adapt syntax and policies to the CI platform in use.

~~~yaml
name: Trusted release

on:
  push:
    branches:
      - protected-release

permissions:
  contents: read

jobs:
  build:
    runs-on: isolated-trusted-builder
    permissions:
      contents: read
    steps:
      - name: Checkout reviewed source
        uses: vendor/checkout@FULL_REVIEWED_COMMIT_SHA
      - name: Build candidate without production credentials
        run: ./scripts/build.sh
      - name: Scan and publish candidate
        run: ./scripts/create-candidate.sh

  deploy:
    needs: build
    runs-on: isolated-deploy-runner
    environment: production
    permissions:
      id-token: write
    steps:
      - name: Verify immutable artifact and provenance
        uses: vendor/verify-artifact@FULL_REVIEWED_COMMIT_SHA
      - name: Deploy approved digest
        uses: vendor/deploy-by-digest@FULL_REVIEWED_COMMIT_SHA
~~~

This is an illustrative skeleton. In production implementations, the build job must upload artifacts to an access-controlled store and record digest/provenance; the deploy job must retrieve the exact artifact by digest, verify origin, and avoid checking out and running scripts from source. Actions must be pinned to reviewed commit SHAs. OIDC trust policies must grant production roles exclusively to approved deploy workflows/jobs. Build jobs must possess no production secrets or ability to assume this role.

If the pipeline supports job-level permissions, declare them per job. If not, separate workflows/repositories or use a credential broker to enforce the same boundary.

## 20. Caution with Artifacts from Untrusted Workflows

A dangerous pattern occurs when a privileged workflow runs after a pull request workflow completes and downloads artifacts from that run. Artifacts can contain executables, scripts, archive path traversals, or payloads crafted to exploit consumers.

Before consuming artifacts:

- Verify source run ID and repository.
- Verify event type and commit SHA.
- Verify artifact digest and provenance.
- Never execute files inside the artifact.
- Inspect archive paths, symlinks, and resource limits.
- Parse data strictly by schema instead of executing it.
- Promote only artifacts produced by trusted builders per policy.
- Never let privileged workflows fetch artifacts by generic name or latest run.

PR artifacts can serve previews or isolated tests, yet must never convert automatically into production releases. A privileged workflow merely downloading an artifact is not inherently safe; how it unpacks, parses, renders, or processes data still requires strict control.

## 21. Vetting Third-Party Workflows and Actions

Actions/plugins execute code inside the same job and can access tokens or environments granted to that job. Consequently, deploy jobs must minimize third-party components.

Best practices:

- Pin actions by full commit SHA.
- Review action source and releases.
- Use only actions essential for deployment.
- Restrict permissions before invoking actions.
- Do not pass secrets to actions that do not need them.
- Verify whether actions upload logs, environments, or workspaces.
- Prefer managed deploy tools with reproducible builds.
- Monitor advisories and version updates.
- Never fetch actions or scripts via mutable tags in production jobs.

Even a pinned action can have vulnerabilities or compromised dependencies. Pinning freezes content for review and traceability; it does not replace verifying sources, permissions, and security updates.

## 22. Preventing Leaks via Logs, Processes, and Filesystems

Even when deploy jobs do not check out source, credentials can still leak through commands, logs, or temporary files.

Controls:

- Never enable shell tracing when credentials are present.
- Never pass secrets in command-line arguments.
- Never dump environment or sensitive process metadata.
- Use secure file descriptors/secret mounts when supported by tools.
- Delete temporary files per policy and use ephemeral filesystems.
- Restrict logging of commands containing tokens or headers.
- Enable redaction and test masking with synthetic data.
- Never store kubeconfigs or cloud credentials in workspaces/artifacts.
- Prevent other steps in the same job from reading credential files unnecessarily.
- Disable unnecessary debug or diagnostic modes.

Log masking is only a leak-mitigation measure; it does not stop processes with read access from exfiltrating secrets over the network. Permissions and execution boundaries remain the primary controls.

## 23. Handling Emergency Deployments Without Expanding Build Privileges

Situations may arise requiring emergency deployment. Never solve them by granting production privileges to build jobs or pull requests.

Emergency procedures require:

- Identifying an artifact with verifiable digest and origin.
- Using a separate release workflow with controlled deploy identities.
- Requiring emergency approval from an authorized decision-maker.
- Constraining resources, actions, and credential lifetimes.
- Recording justification, incident/change reference, and approver.
- Never running source scripts or rebuilding inside production jobs.
- If a new artifact must be built, build in an isolated trusted builder and pass through verification gates.
- Performing post-deployment reviews and audit checks.
- Revoking exceptions or temporary permissions upon completion.

If an artifact's origin cannot be verified or signs of compromise exist, emergency procedures must never turn it into a trusted artifact solely due to urgency. Select safe recovery options per incident procedures.

## 24. Testing Privileged Boundaries

Test both allowed and denied behaviors to prove untrusted jobs cannot gain production privileges.

| Test case | Expected result |
|---|---|
| Fork PR runs tests | No production secrets or production OIDC roles |
| PR edits build script | Script runs only on isolated untrusted runner |
| PR edits workflow permissions | Gate policy cannot be disabled by PR itself |
| Package install hook in build | No production credentials available to read |
| Untrusted job probes metadata/cloud endpoints | Blocked by identity/network policies |
| Untrusted job writes cache | Cannot write to trusted namespaces |
| Deploy job pulls artifact by digest | Accepts only artifacts with valid provenance |
| PR artifact routed into deploy | Rejected by builder/source policy |
| Artifact swapped after approval | Digest mismatch; requires re-approval/re-gating |
| Deploy job attempts source checkout and script run | Policy/linter or review gate flags it |
| OIDC token from test workflow | Production trust policy rejects |
| Untrusted runner tries reaching cluster | Network and IAM deny |
| Deployment action outside allowlist | Gate rejects |
| Credentials expire after deploy | Cannot be reused for subsequent operations |

Use canary credentials lacking production privileges and test endpoints. Never test by putting production secrets into pull requests. Record principal, workflow run, permissions, network result, and artifact digest.

## 25. Common Mistakes

- **Building and deploying in the same job:** build code inherits production privileges.
- **Checking out PRs in privileged workflows:** contributors can steer commands using strong tokens.
- **Granting secrets workflow-wide:** unrelated steps can read credentials.
- **Trusting internal contributors blindly:** internal accounts do not guarantee safe code.
- **Using shared self-hosted runners:** state or credentials can persist across trust domains.
- **Using caches as artifact handoffs:** untrusted job writes can enter releases.
- **Deploying by mutable tags:** artifacts can swap after gates checked them.
- **Running scripts inside artifacts:** data turns into executable code in privileged jobs.
- **Using one cloud role for all jobs:** build/test can inherit deploy privileges.
- **Granting broad rights to third-party actions:** actions can use job tokens and secrets.
- **Relying solely on approvals:** approvals do not prove exact artifact digest or origin.
- **Assuming non-checkout deploy jobs are sufficient:** plugins, artifact parsers, or command inputs can still execute code.
- **Skipping negative path tests:** boundaries remain assumed rather than proven.

## 26. Completion Criteria for Separating Untrusted Code from Production Deployment

A pipeline achieves proper privilege separation when:

1. Untrusted sources, trusted builds, and privileged deploys are clearly classified.
2. Pull requests/forks execute in jobs without production secrets or roles.
3. All build scripts, tests, package hooks, and plugins run outside production jobs.
4. Deploy jobs never check out or execute arbitrary code from repositories.
5. Runners, workspaces, caches, daemons, and networks are isolated by trust domain.
6. Production OIDC/cloud roles are issued exclusively to approved deploy workflows/jobs.
7. Build, signing, publishing, and deployment have distinct identities/permissions.
8. Artifacts transfer via access-controlled stores with digests and provenance.
9. Deploys verify signer, source, workflow, scan results, and artifact digest.
10. Deployments use the exact verified and approved digest.
11. Deployment configurations are validated and managed independently.
12. Approvals bind to specific artifacts/releases and invalidate on digest changes.
13. Logs, processes, and filesystems do not expose credentials.
14. Emergency procedures do not widen permissions for untrusted builds.
15. Negative tests prove out-of-scope PRs, artifacts, and identities are denied.
16. Audits link source commit, builder, artifact digest, deploy identity, and environment.

If a platform lacks strong enough job/identity/runner isolation, split workflows or runner pools, deploy a dedicated broker, or shift deploy actions to a policy-enforcing control plane. Never rely on a single job label or branch condition as a privilege boundary.

## 27. Frameworks and Reference Documents

The following resources support designing boundaries between untrusted builds and privileged deployments:

- **OWASP CI/CD Security Cheat Sheet:** workflow, runner, token, and deployment pipeline risks.
- **GitHub Actions Security Hardening:** token permissions, untrusted inputs, self-hosted runners, and workflow triggers.
- **GitHub Actions documentation — Events that trigger workflows:** trigger behaviors and execution contexts, including pull request events.
- **GitLab CI/CD security guidance:** protected environments, runners, variables, and deployment permissions.
- **NIST SP 800-218, Secure Software Development Framework (SSDF):** securing builds, releases, and development workflows.
- **SLSA:** provenance, builder identity, and build assurance levels.
- **in-toto Attestation Framework:** binding artifacts to evidence and supply chain steps.
- **NIST SP 800-207, Zero Trust Architecture:** identity verification and context-based authorization.
- **CIS Controls:** access control, auditing, and operational environment protection.

Trigger names, permissions, and token behaviors depend on the specific CI/CD platform and version. Verify current documentation, inspect actual workflows, and test denied cases. The objective is ensuring untrusted code cannot run inside contexts with production privileges, while deploy jobs execute only minimal operations on verified and approved artifacts.
