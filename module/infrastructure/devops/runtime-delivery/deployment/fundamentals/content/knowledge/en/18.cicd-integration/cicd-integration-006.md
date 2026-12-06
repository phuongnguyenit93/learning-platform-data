# Protecting Critical Environments from Untrusted Code or Proposals

CI/CD pipelines frequently execute code contributed by many people and multiple sources. A pull request can come from an external contributor, an experimental branch, an automated bot, or a compromised account. Source code, pipeline configuration, build scripts, dependencies, and artifacts can all contain unwanted behavior. If a pipeline runs those contents with access to production, secrets, or internal infrastructure, an untrusted change can become an entry point into critical environments.

Protecting critical environments requires clearly separating code sources, execution permissions, pipeline identities, releasable artifacts, and authorized approvers. An untrusted proposal may still need building and testing, yet it must run inside an isolated environment with minimal permissions. Deploying to staging or production requires a separate trust chain grounded in reviewed changes, verified artifact provenance, and just-in-time deployment permissions.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this topic connects CI/CD with managing target environments, artifacts, configuration, and safe releases. The objective is to let teams keep accepting contributions and running automated checks while preventing untrusted code or proposals from exercising critical environment permissions.

## 1. Identifying critical environments and trust boundaries

Not every environment carries the same risk profile. Before designing a pipeline, classify environments by data sensitivity, access permissions, and impact if altered.

| Environment type | Purpose | Typical controls needed |
|---|---|---|
| Local / sandbox | Individual development and experimentation | Mock data, local permissions, no critical credentials |
| Preview / ephemeral | Change review or PR testing | Per-PR isolation, quotas, synthetic data, restricted permissions |
| Development / integration | Integrating changes that passed baseline controls | Separate secrets, test services, limited access |
| Staging / pre-production | Verifying release candidates | Identified artifacts, production-like config, appropriate approvals |
| Production | Serving real users and live data | Strict deploy permissions, audit, approval, monitoring, and rollback |

A trust boundary is the point where data or actions from a lower-trust zone can influence a higher-trust zone. Examples include:

- A pull request from a fork submitting code to the main repository.
- A pull request workflow requesting write permission to the repository.
- Build scripts running on a runner holding cloud credentials.
- Artifacts produced by an untrusted job being consumed by a high-privilege deploy job.
- Caches from an external branch being restored inside a release pipeline.
- A user posting a comment or label to trigger deployment actions.

Every boundary needs validation checks and permission limits. Never assume a change is trustworthy based solely on branch name, submitter name, or a passing pipeline run.

## 2. Treating all executable content as part of the attack surface

Application code is not the only risk vector. Pipelines can execute many components:

- Workflow and pipeline definition files.
- Build, test, migration, and deploy scripts.
- Dockerfiles, buildpacks, or image configurations.
- Package manager hooks and dependency install scripts.
- Third-party actions, plugins, or tasks.
- Test fixtures, generators, and tools downloaded at runtime.
- Makefiles, shell scripts, and indirectly invoked commands.
- Artifacts, caches, and output files from other jobs.

A pull request modifying only a single test file can still add commands run during dependency installation or alter the pipeline to exfiltrate secrets. A Dockerfile change can add a step transmitting data externally. A test can read environment variables and send those values over the network.

Therefore, whenever a pipeline executes unreviewed code, assume that code can run arbitrary commands within the runner's permission scope. Limiting runner and job permissions matters more than merely trying to detect a few malicious code patterns.

## 3. Separating untrusted code testing from deployment permissions

A secure model typically splits the pipeline into distinct privilege zones:

1. **Untrusted change validation:** linting, unit tests, and static checks run with minimal read permissions and no production secrets.
2. **Candidate build:** creates candidate artifacts on an isolated runner with no access to critical environments.
3. **Review and merge:** changes pass branch protection and review rules.
4. **Trusted build/release:** a pipeline from an accepted revision creates or verifies artifacts with provenance.
5. **Deploy:** a dedicated job fetches artifacts by digest, verifies origin, and receives environment permissions only for the duration needed.
6. **Post-deploy verification:** smoke tests and health checks run with read-only or tightly scoped business permissions.

Job separation is meaningful only when permission boundaries are genuinely isolated. If an untrusted test job can write to a workspace consumed by a privileged deploy job, or modify scripts invoked in a later step, both jobs collapse into a single high-privilege execution path.

Deploy jobs should run protected deployment logic from a trusted branch or repository. Artifacts are fetched from the registry by immutable identifier; never execute arbitrary deploy scripts packaged from a pull request with production credentials.

## 4. Least privilege for pipeline tokens and identities

Each job should hold only the permissions needed to complete its task. Repository tokens, cloud tokens, and service accounts can create major blast radius if compromised.

Core principles:

- Default token permissions to read-only or no permissions when unneeded.
- Grant write permissions only to jobs and steps that genuinely need to write.
- Never share a single administrative token across all workflows.
- Scope permissions by repository, branch, environment, resource, and time.
- Separate source read, package write, release creation, and deployment permissions.
- Revoke or expire short-lived credentials after the job completes.
- Audit permission issuance and usage.
- Review inherited permissions from organizations, projects, or runners.

A job running only unit tests rarely needs permission to create releases, update branches, publish packages, or access clusters. A deploy job may need permission to update one service in a specific namespace, without needing administrative access across the entire cloud account.

Never assume platform-issued automatic tokens are harmless. Depending on configuration, such tokens can allow reading private repositories, posting comments, creating tags, modifying artifacts, or calling other APIs.

## 5. Managing secrets by environment and time of use

Secrets include API keys, database passwords, signing keys, registry tokens, cloud credentials, and certificates. Once untrusted code can read a secret, it can exfiltrate it via logs, network requests, or artifacts.

Safeguards:

- Never supply production secrets to workflows running code from forks or untrusted branches.
- Use separate secrets for preview, development, staging, and production.
- Inject secrets only into the specific job and step that require them.
- Prefer secret managers and short-lived credentials over long-lived environment variables.
- Never print secrets or secret-bearing payloads to logs.
- Never embed secrets into artifacts, caches, image layers, or test files.
- Rotate credentials upon suspected exposure.
- Restrict network egress to limit secret exfiltration paths.
- Audit secret access controls across workflows, runners, and cloud identities.

Log masking for secrets is only a secondary safeguard. It cannot stop a script from sending a secret over HTTP, encoding a secret before logging, splitting the value, or saving it to an artifact. The primary protection is withholding secrets from untrusted code.

## 6. Using OIDC and short-lived credentials for cloud access

Many CI/CD platforms support OpenID Connect (OIDC) so workflows receive identity tokens and exchange them for short-lived cloud credentials. This mechanism eliminates storing long-lived access keys inside repositories.

For safe usage, cloud trust policies must validate key claims:

- Issuer matches the trusted CI/CD system.
- Audience matches the receiving service.
- Repository or project matches.
- Branch, tag, or ref matches an allowed source.
- Environment matches the target environment.
- Workflow identity or reusable workflow matches if the platform provides that claim.
- Credentials carry short lifetimes and minimal permission scopes.

Simply enabling OIDC in a workflow is insufficient. If the trust policy accepts every repository, branch, or environment in an organization, untrusted code can still request credentials.

Create separate roles per environment or resource group. The production role trusts only pipelines from protected sources and approved production environments. Preview roles have permission only to create temporary resources in an isolated zone with quotas and TTLs.

## 7. Protecting workflow triggers and external events

Triggers determine when a pipeline runs and with what data. Events such as pull requests, issue comments, tags, releases, workflow completions, and manual dispatches carry different trust levels.

Verify:

- Whether the event came from an internal repository or a fork.
- Which revision supplies the workflow definition.
- Which code is checked out and executed.
- Which tokens and secrets are available in that context.
- Whether user inputs can influence commands or file paths.
- Whether downstream jobs trust artifacts and outputs from upstream jobs.

Some platforms provide triggers that run workflows in the target repository's context to comment on or label pull requests. If such a privileged workflow checks out and executes pull request code, it runs untrusted code with target repository privileges. This boundary demands strict control.

Never treat a comment, label, or branch name alone as sufficient authorization to grant production permissions. These inputs can be created by people lacking deployment rights or spoofed through loose workflow rules.

## 8. Preventing command injection from pull request data

Branch names, pull request titles, comments, tag names, filenames, and input values are external data. Concatenating them directly into shell commands allows special characters to alter the executed command.

A dangerous design pattern is interpolating a pull request title directly into a shell string and executing it. Safer practices include:

- Passing data through inputs or environment variables handled according to shell quoting rules.
- Never interpolating untrusted data into dynamic scripts.
- Using allowlists for values expected to match a specific format.
- Validating input length, characters, and ranges.
- Avoiding `eval` or mechanisms that interpret strings as commands.
- Using structured data-processing libraries instead of shell scripting where possible.
- Separating display values from control parameters.

Proper escaping for one shell does not protect data when forwarded to SQL, template engines, YAML, PowerShell, or another command. Identify the final execution context receiving the data and encode/validate specifically for that context.

## 9. Runners must be isolated and short-lived

Runners executing pipelines can read source, access networks, use filesystems, and spawn child processes. If a runner is reused across jobs with different trust levels, an untrusted job can leave behind processes, files, credentials, or configurations that affect the next job.

Prefer:

- Ephemeral runners or single-use VMs/containers for untrusted jobs.
- Dedicated workspaces and filesystems per job.
- Never running untrusted PRs on persistent runners holding internal access.
- Never sharing the Docker socket or host filesystem with untrusted jobs.
- Never attaching cloud credentials, SSH agents, or kubeconfigs to validation runners.
- Enforcing CPU, memory, duration, and disk limits.
- Restricting network egress to only necessary endpoints.
- Tearing down runners after jobs and verifying temporary credentials are revoked.
- Updating runner images and tools through a controlled process.

If self-hosted runners are necessary, create separate pools by trust level. Runners for external pull requests should reside in a network segment unable to reach production, secret managers, or sensitive metadata services. Never rely on post-job workspace cleanup to replace OS and identity isolation.

## 10. Preventing caches and artifacts from becoming privilege escalation paths

Caches speed up builds but can carry content created by previous jobs. If an untrusted job populates a cache and a privileged release job restores it, malicious content can execute in a trusted context.

Ensure you:

- Partition caches by repository, branch, and trust level.
- Never restore caches created by forks or untrusted PRs inside privileged jobs.
- Avoid overly broad fallback cache keys that cause release jobs to pull wrong caches.
- Never store secrets, tokens, or credential files in caches.
- Scope artifacts per run with immutable identifiers.
- Validate filenames, paths, sizes, and file types when downloading artifacts.
- Never execute scripts from unverified artifacts.
- Separate candidate PR artifacts from release-eligible artifacts.

Artifacts should be identified by digest rather than names like `latest` or `build-123`. Deploy jobs must verify digests before use. If an artifact was created by an untrusted workflow, renaming or copying it into a release job does not make it trustworthy.

## 11. Verifying artifact provenance and software supply chain

Production artifacts need evidence of how they were produced. Provenance can capture:

- Source repository and commit SHA.
- Builder or workflow identity.
- Build timestamp.
- Dependencies and base images.
- Core build steps.
- Artifact digest.
- Check results and signatures/attestations.
- Relationship between artifact and release.

Release pipelines can verify signatures, attestations, and policies before permitting deployment. Both the signing identity and how the attestation was generated must be trusted; an artifact signed by an overly privileged workflow running untrusted code may have a technically valid signature yet fail release policy.

Build one immutable artifact and promote the same digest across environments. Do not rebuild separately for staging and production if you want to guarantee tested contents match released contents. Environment configuration is supplied separately and tracked in the release record.

## 12. Protecting environments with approvals and policies

Critical environments require policies defining who or which workflows may deploy. Controls can include:

- Designated reviewers.
- Operations teams or service owners.
- CODEOWNERS or approvals for sensitive workflows/configurations.
- Passing required checks.
- Protected branches/tags.
- Deployment windows or change freezes.
- Artifact provenance and security scan checks.
- Environment protection rules enforced before issuing secrets and deploy permissions.

Approvals should bind to a specific release: commit, artifact digest, target environment, and configuration changes. If the artifact or commit changes after approval, re-evaluate approval per policy.

Manual approval does not replace technical isolation. If a workflow runs PR code with production secrets before pausing for approval, having an approval gate at the end does not protect secrets already accessed. Permissions must be granted after gates and only to trusted deployment jobs.

## 13. Protected environments and stage-scoped permissions

An environment protection rule can require approvals, restrict eligible branches, and release secrets only when a job is authorized for that environment. Configure proper boundaries:

- Production accepts only protected branches or tags.
- Approvers cannot self-approve when policy requires separation of duties.
- Deploy jobs receive production credentials only after approval completes.
- PR test jobs cannot reference the production environment.
- Environment secrets are never forwarded to unprivileged downstream jobs.
- Deployment concurrency is bounded to prevent concurrent releases from overwriting each other.
- Audit logs record who approved, which artifact deployed, and the outcome.

If the platform lacks adequate environment gates, use a dedicated deployment pipeline/repository or a deployment controller enforcing independent policy. The aim is establishing a verifiable boundary between testing jobs and environment-mutating jobs.

## 14. Controlling changes in workflow files and pipeline configuration

Workflow definitions can grant permissions, read secrets, pull dependencies, and deploy applications. Consequently, workflow modifications require the same review rigor as critical infrastructure changes.

Measures include:

- Requiring review from pipeline owners or the platform team.
- Protecting workflow files, deploy scripts, and policies via CODEOWNERS or equivalent rules.
- Running linters and policy checks on token permissions, triggers, runners, and secret access.
- Using only approved actions/plugins pinned by version or immutable commit where appropriate.
- Inspecting scripts invoked indirectly via Makefiles, package scripts, and Dockerfiles.
- Monitoring changes to roles, environments, secret mappings, and network access.
- Preventing PR workflows from modifying their own protection policies and immediately exercising new privileges in the same context.

A pull request can contain both application code changes and workflow changes. Both must be reviewed for their distinct risks; standard application code review does not automatically cover the impact of a line granting cloud permissions.

## 15. Distinguishing preview testing from critical environment deployment

Preview environments are helpful for seeing how an application behaves, yet must be engineered so untrusted code has no path to production.

Previews should have:

- Dedicated namespaces, accounts, or projects.
- Synthetic or approved test data.
- Separate secrets without reusing production secrets.
- Least-privilege service accounts.
- Restricted network egress and ingress.
- No direct connectivity to production databases or message brokers.
- Quotas, TTLs, and automated cleanup.
- Protected URLs if exposing sensitive functionality or data.
- Cost and resource monitoring.

If a PR originates from a fork, do not grant secrets just to make previews work. Run secret-free checks first, or require a separate approved workflow to spin up previews with restricted test data and permissions.

A passing preview does not mean the artifact qualifies for production. It is just one test signal in the release chain.

## 16. Trust-boundary separation pipeline pattern

The following example shows a vendor-neutral logical structure. Job names and conditions must map to the actual CI/CD platform.

~~~yaml
stages:
  - validate_untrusted
  - build_candidate
  - review_and_merge
  - build_release
  - verify_provenance
  - approve_environment
  - deploy
  - post_deploy_verify

validate_untrusted:
  source: pull_request_revision
  runner: ephemeral_isolated
  token_permissions: read_only
  secrets: none
  network: restricted
  actions:
    - lint
    - unit_tests
    - static_analysis

build_candidate:
  source: pull_request_revision
  runner: ephemeral_isolated
  credentials: none
  output: candidate_artifact
  trust_level: untrusted

build_release:
  source: protected_commit
  runner: trusted_ephemeral
  credentials: short_lived
  output: immutable_artifact_with_provenance

verify_provenance:
  input: immutable_artifact_digest
  checks:
    - trusted_builder
    - approved_source_revision
    - signature_and_attestation
    - security_policy

deploy:
  depends_on:
    - verify_provenance
    - approve_environment
  source: immutable_artifact_digest
  credentials: environment_scoped
  target: protected_environment
~~~

The essential point is that candidate artifacts from pull requests are never fed directly into deploy jobs. After changes merge into protected sources, the release pipeline builds or verifies the artifact under policy. Deploy jobs receive only the verified digest and environment credentials after gates complete.

## 17. Approvals must bind to specific contents

A generic Approve button creates confusion if it omits what is being authorized. Approvers need to see:

- Repository and commit.
- Artifact digest and provenance.
- Target environment.
- Configuration or migration changes.
- Test and scan results.
- Affected traffic scope or tenants.
- Rollback/forward-fix plan.
- Person or workflow requesting deployment.

If after approval the pipeline pulls a different artifact, resolves a mutable tag, or checks out an updated branch, the original approval may no longer represent what is actually deployed. Bind release records to immutable digests and revalidate before modifying environments.

## 18. Protecting data and supporting services

Even when runners lack production secrets, a workload deployed to a preview environment might still attempt to reach internal resources if networking permits it.

Design network policies:

- Allow connections only to required test dependencies.
- Block routes to production databases, metadata endpoints, and sensitive control planes.
- Restrict outbound traffic to necessary domains or services.
- Use dedicated DNS and endpoints for previews.
- Scope object storage and queue access by namespace.
- Isolate tenants and credentials across environments.
- Monitor anomalous connections from preview workloads.

Never use raw production data inside previews. If representative data is needed, generate synthetic data or use a verified anonymization pipeline. Anonymized data still requires evaluation for re-identification risk and policy compliance.

## 19. Pre-checks before granting deployment permissions

Before a deploy job runs, the pipeline should verify:

1. Source revision belongs to a protected branch or tag.
2. Required reviews and required checks passed.
3. Workflow definitions and deploy scripts were reviewed per policy.
4. Artifact digest matches the release record.
5. Provenance originates from a trusted builder and workflow identity.
6. Artifact scans and policy checks passed.
7. Migrations and schemas are compatible with running versions or have an approved plan.
8. Environment approval remains valid for that exact release.
9. Credentials are issued for the right environment and scope.
10. Deployment concurrency and maintenance policies permit execution.

These conditions should be re-evaluated right before mutating the environment, especially when pipelines wait a long time for approval. Do not rely on stale checks from an older job if source, artifacts, or policies changed.

## 20. Incident response when pipeline or artifact compromise is suspected

If an untrusted workflow is found to have accessed secrets or environment privileges, treat it as a security incident:

- Halt running pipelines or deployments if safe to do so.
- Revoke potentially exposed tokens, credentials, and sessions.
- Disable affected roles or trust policies.
- Identify related workflow runs, commits, runners, and artifacts.
- Inspect audit logs, cloud activity, registries, secret managers, and network egress.
- Isolate suspect runners or workloads.
- Verify published artifacts and consider rebuilding from clean sources.
- Rotate signing keys if compromise is suspected.
- Inspect data modifications and created resources.
- Document timeline, scope, and remediation actions.

Do not merely delete logs or runners and consider the incident closed. Preserve evidence per investigation policy, determine what permissions were exercised, and check for persistence or out-of-band changes outside the pipeline.

## 21. Checklist for protecting critical environments

On change sources:

- [ ] Classify PR sources, branches, tags, and workflow triggers.
- [ ] Separately review changes to workflows, deploy scripts, and policies.
- [ ] Protect branches/tags and enforce required checks.
- [ ] Never treat comments, labels, or branch names as proof of trust.

On execution:

- [ ] Untrusted code runs on isolated, preferably ephemeral runners.
- [ ] Validation jobs have no production secrets.
- [ ] Tokens hold minimum permissions and appropriate lifetimes.
- [ ] Runners, Docker sockets, or workspaces are never shared across trust levels.
- [ ] External inputs are treated as data, never interpolated into shells.
- [ ] Caches and artifacts are partitioned by trust level.

On release:

- [ ] Releases build from protected source revisions.
- [ ] Artifacts carry immutable digests and provenance.
- [ ] Deployments verify signatures/attestations and policies.
- [ ] Environment approvals bind to exact commits, artifacts, and targets.
- [ ] Production credentials are issued only after gates pass.
- [ ] Deploy jobs run trusted logic, never arbitrary scripts from PRs.

On environments:

- [ ] Previews are isolated from production networks and data.
- [ ] Secrets, service accounts, and endpoints are separated by environment.
- [ ] Quotas, TTLs, cleanup, and auditing are in place.
- [ ] Post-deploy checks and recovery plans exist.
- [ ] Credential revocation and compromise investigation procedures are established.

## Conclusion

Protecting critical environments in CI/CD starts by distinguishing untrusted code from accepted sources and maintaining strict permission boundaries across the pipeline. Pull requests can be tested in isolated runners with minimal read access without receiving production secrets or credentials. Artifacts need digests and provenance, deploy jobs must run trusted logic, and environment privileges are granted only once appropriate checks and approvals pass.

By combining branch protection, workflow reviews, least-privilege tokens, conditional OIDC, ephemeral runners, partitioned caches/artifacts, environment gates, and auditing, teams can continuously accept contributions while safeguarding the path to staging and production.
