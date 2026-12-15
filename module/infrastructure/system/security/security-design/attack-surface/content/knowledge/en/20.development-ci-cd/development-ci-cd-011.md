# Release credentials

Release workflows typically require credentials to fetch dependencies, push images or packages to registries, sign artifacts, create releases, update infrastructure, and deploy applications. These credentials can be access tokens, API keys, SSH keys, client certificates, signing keys, cloud roles, workload identities, or tokens issued by CI platforms. They connect pipelines to high-privilege systems and thus form a critical part of the development and CI/CD attack surface.

**Release credentials** are authentication secrets or machine identities used during building, signing, releasing, promoting, and deploying software. Credentials may represent a person, pipeline, runner, release service, package publisher, or deployment workload. Every credential requires an owner, purpose, permission scope, lifetime, storage location, usage pattern, rotation mechanism, and revocation process.

If release credentials leak, attackers can publish malicious packages, swap images, sign forged artifacts, create unauthorized releases, or deploy code into production. Risk does not stem solely from secrets committed to repositories. Credentials can leak in logs, build outputs, caches, compromised runners, artifacts, debug sessions, or via untrusted workflows granted overly broad permissions.

Secure design should prioritize workload identities and short-lived credentials, scope permissions per step, separate environments and duties, protect runners, require artifact verification prior to deployment, and record audit logs to trace which credentials were used where.

## 1. Release credentials in the software supply chain

A release pipeline may use multiple distinct credentials. Never combine everything into one token holding repository read, registry write, artifact signing, and production deploy permissions.

Typical stages:

1. Source checkout: accessing repositories and submodules.
2. Dependency retrieval: downloading packages from private registries or artifact stores.
3. Build: accessing caches, builders, and needed resources.
4. Artifact publish: pushing packages or container images.
5. Signing: signing images, packages, manifests, or provenance.
6. Release management: creating releases, tags, or metadata.
7. Promotion: advancing the identical artifact through staging and production.
8. Deployment: updating workloads or infrastructure.
9. Post-deploy: health checks, telemetry, and rollbacks.

Each stage should use its own identity where possible. A build step's credential need not be allowed to deploy to production; a dependency-reading credential does not need package publish permissions; a signing identity should not have permission to edit source code.

### 1.1. Common credential types

| Type | Purpose | Primary risks |
|---|---|---|
| Repository token | Check out source or update release metadata | Out-of-scope repository read/write |
| Package registry token | Pull or publish packages | Package poisoning, artifact substitution |
| Container registry credential | Pull/push images | Image substitution or reading internal images |
| Cloud access key | Access cloud resources | Long-lived credential, broad permissions |
| OIDC workload token | Federate CI identity with cloud roles | Overly broad trust policies |
| SSH key/certificate | Access hosts or deployment targets | Pivoting, accessing out-of-scope machines |
| Client certificate | Service-to-service authentication | Exposed private key or overly broad trust |
| Artifact signing key | Sign packages, images, or releases | Signing malware as trusted artifacts |
| Release API token | Create releases, tags, or deploy | Out-of-process releases |
| Database migration credential | Modify production schemas | Data access or destruction |

### 1.2. Credentials are not just secret files

A credential can be a short-lived token issued when a job starts, a certificate issued via workload identity, IAM permissions bound to a runner, or signatures produced via a signing service. The objective is governing permissions and identities, not merely finding secret strings in files.

A runner may store no persistent secrets yet still hold permissions to call APIs for fresh credentials. Therefore, control runner identities, federation conditions, workflows permitted to request tokens, and target roles granted.

## 2. Credential flow across a release pipeline

~~~mermaid
flowchart LR
  source["Source repository"] --> ci["CI workflow"]
  ci --> runner["Isolated runner identity"]
  runner --> deps["Read dependency registry"]
  runner --> build["Build artifact"]
  build --> publish["Publish identity"]
  publish --> registry["Artifact registry"]
  registry --> attest["Signing / attestation service"]
  attest --> promote["Promotion approval"]
  promote --> deploy["Deployment identity"]
  deploy --> prod["Production environment"]
  runner --> audit["Credential and release audit"]
  publish --> audit
  attest --> audit
  deploy --> audit
~~~

The flow requires trust boundaries across source, workflows, runners, registries, signing services, and production. Compromising one step must not automatically grant control over all remaining steps.

### 2.1. Stage-based trust boundaries

- Pull requests from forks or untrusted branches must never receive production secrets.
- Build runners should not hold release publish permissions without passing policy.
- Publishers write only to designated repositories/package namespaces.
- Signing services sign only artifacts from verified builders/workflows.
- Promotion services verify digests and evidence before granting deploy rights.
- Deployment identities modify only resources belonging to permitted applications and environments.

### 2.2. Read vs. write permissions

Separate read and write permissions. A pipeline needing only to download dependencies should use a read-only token. Publish jobs need write access only to a specific package namespace. Never use an organization-wide admin token solely because one publish operation needs write access.

### 2.3. Per-job credentials

Credentials should be provisioned for the job's duration and expire upon completion. Never pass credentials across artifacts, caches, or outputs for reuse by later jobs. To pass state between jobs, pass references or verified artifacts and issue fresh credentials to the next job.

## 3. Credential design principles

### 3.1. Least privilege

Each credential may perform only required actions on specific resources. Restrict scope by:

- Repository, project, or package namespace.
- Cloud account, subscription, project, or resource group.
- Cluster, namespace, workload, or deployment target.
- Artifact type, signing purpose, and release channel.
- Environment: development, staging, or production.
- Action: read, write, publish, sign, promote, or deploy.

Avoid wildcards over repositories, packages, resources, or environments without reviewed justification.

### 3.2. Short-lived credentials

Short-lived credentials shrink the exploitation window upon leak. Prefer short-lived tokens, short-lived certificates, or temporary cloud credentials over long-lived access keys.

Lifetimes must be sufficient for the task and support refreshing via a verified flow. Do not set expiries so short that jobs resort to writing credentials to files or logs to keep running.

### 3.3. Workload identities over static keys

Where CI platforms and cloud providers support OIDC federation or workload identities, prefer these mechanisms. CI jobs receive tokens bound to workflow identities; cloud providers verify issuer, subject, and audience before issuing temporary credentials.

Federation reduces storing long-lived cloud access keys inside CI secret stores. However, overly broad trust policies still let untrusted workflows obtain roles. Restrict repository, branch/tag, workflow, environment, and audience per platform capabilities.

### 3.4. Separation of duties

Separate code authors, release reviewers, signing services, and deployment identities when risk levels demand it. Never allow a single token to build an artifact, self-approve it, and deploy it into production.

### 3.5. No shared credentials

Shared credentials obscure which person or job used them and make revocation impact numerous systems. Create distinct identities per application, environment, pipeline, and purpose.

### 3.6. Owned credentials with lifecycles

Every credential requires an accountable owner, creation date, purpose, scope, expiry, storage location, usage points, and revocation plan. Credentials lacking owners or unused over extended periods must be reviewed and retired per procedure.

## 4. CI runners and workflow identities

Runners are where credentials are exercised. A compromised runner can read environments, filesystems, process memory, workspaces, or tokens issued to the job.

### 4.1. Runner isolation

- Use ephemeral runners for releases and high-privilege jobs.
- Separate untrusted pull request runners from release runners.
- Never reuse workspaces across jobs of differing trust levels.
- Never run untrusted jobs on persistent runners holding secrets or credential caches.
- Restrict network egress to required registries, identity providers, and services.
- Keep runner images, agents, plugins, and toolchains updated.
- Destroy runners after sensitive jobs.

### 4.2. Workflow permissions

CI platforms may issue default tokens to workflows. Explicitly configure permissions at minimum; never leave all workflows with repository write, package publish, or release creation privileges.

Separate build, test, publish, sign, and deploy workflows. A workflow running from a pull request should not share the permission set of a production release workflow.

### 4.3. Triggers and workflow sources

Inspect triggers such as `pull_request`, `push`, `tag`, `release`, `workflow_dispatch`, `schedule`, and `repository_dispatch`. A high-privilege workflow triggerable from untrusted branches or events creates a credential takeover path.

Review:

- Who can create or edit workflow files?
- Who can create tags or releases?
- Can fork pull requests access secrets?
- Does the workflow run code from unprotected branches?
- Which tokens can reusable workflows or external actions receive?
- Can arbitrary inputs be passed into privileged scripts?

### 4.4. Workflow pinning

Pin reusable workflows, actions, plugins, and tools to verified commits or versions when supported by the platform. Mutable tags can be moved to different code, causing future jobs to execute unexpected contents.

## 5. Secret stores and credential delivery

Secret stores centralize management, yet do not inherently guarantee credential safety. Restrict who can read secrets, which workflows can request them, and where credentials are used.

### 5.1. Secret managers

Use approved secret managers or CI secret stores instead of hardcoding in source, Dockerfiles, scripts, or manifests. Partition secrets by environment and project; never use one secret organization-wide.

### 5.2. Injecting secrets at job runtime

Provision secrets only to steps needing them. Avoid placing secrets in workflow-wide global environments if many steps do not need them. Restrict child processes and scripts capable of reading the environment.

### 5.3. Delivering via files

Some tools require credentials as files. Create temporary files with minimal permissions, place them in job-isolated directories, and delete them after use. Never place credential files into artifacts, caches, or reused workspaces.

File deletion does not guarantee removal from snapshots or filesystem backing stores. For sensitive credentials, prefer mounts/in-memory mechanisms or short-lived credential helpers.

### 5.4. Masking and logs

CI masking hides certain secret values in logs, but is not a complete security boundary. Encoding, substrings, base64, transformations, debug outputs, or file writes can leak credentials.

Never print environments, shell traces, HTTP request headers, or command lines containing tokens. Never substitute masking for least privilege and runner isolation.

### 5.5. Secrets in caches and artifacts

Do not cache directories holding credentials, `kubeconfig`, `.npmrc`, `.pypirc`, `netrc`, or cloud configs without clear justification and explicit controls. Inspect artifacts and caches before sharing across jobs or projects.

## 6. OIDC federation and cloud workload identities

OIDC federation enables CI jobs to prove identity via CI-platform-issued tokens rather than storing long-lived cloud access keys.

### 6.1. Claims to verify

Trust policies should check:

- Issuer: the token-issuing system.
- Audience: intended recipient permitted to accept the token.
- Subject: repository, project, branch, tag, or environment.
- Workflow identity: specific workflow or reusable workflow where supported by the provider.
- Repository owner or project namespace.
- Event or ref conditions where applicable.
- Token lifetime and signature verification procedures.

Do not verify issuer alone. If every workflow from the same issuer can obtain a production role, the trust policy remains overly broad.

### 6.2. AWS, Azure, and Google Cloud

Cloud platforms map OIDC tokens and policies differently. When implementing, follow provider documentation and inspect exact conditions:

- AWS typically uses IAM OIDC providers and role trust policies with conditions on audience and subject.
- Azure can use federated identity credentials binding issuer, subject, and audience to Microsoft Entra identities.
- Google Cloud can use Workload Identity Federation providers with attribute conditions restricting principals.

Never copy sample trust policies without substituting repository, branch, environment, and audience. Overly broad wildcard conditions can let forks or unprotected branches obtain production roles.

### 6.3. Separating roles by environment

Create distinct roles for development, staging, and production. Production roles are issued only from protected workflows and environments; never share one role with deploy permissions across all environments.

### 6.4. Token exchange

The CI's OIDC token and the cloud credential issued post-exchange are two distinct credentials. Never log raw tokens or temporary credentials. Restrict token audience, lifetime, permissions, and usable locations.

## 7. Package registries and artifact publishing

Credentials publishing packages or images can alter artifacts trusted downstream.

### 7.1. Separating pull and push

Use read-only tokens for dependency retrieval. Only approved release jobs hold package push permissions. Do not grant delete or overwrite permissions unnecessarily.

### 7.2. Namespace and repository scoping

Restrict credentials to specific package namespaces, projects, or repositories. Avoid tokens permitted to publish every package across an organization.

### 7.3. Immutable releases

Protect release tags and versions from overwrites. Bind artifacts to digests and source revisions. If the registry supports immutable tags, enable policies for release artifacts.

### 7.4. Dependency confusion

Credentials reading internal registries must be configured so package managers prioritize the right source. Prevent internal packages from unexpectedly being replaced by public packages sharing names or having higher versions.

### 7.5. Publishing provenance

Bind artifacts to source commits, builder identities, workflow runs, dependency materials, and build provenance. Consumers must verify evidence before trusting packages.

## 8. Artifact signing and signing credentials

Signing keys are high-value because signatures identify artifacts as published by a trusted identity. If attackers can exercise a signing identity, they can sign malicious artifacts.

### 8.1. Protecting private keys

- Never store private signing keys in repositories or container images.
- Never place keys onto persistent runners.
- Prefer HSMs, KMS, or signing services.
- Restrict principals permitted to request signing.
- Restrict signable artifact types and digests.
- Audit all signing requests.
- Maintain rotation, revocation, and incident response workflows.

### 8.2. Keyless signing

Keyless signing uses short-lived OIDC identities and ephemeral certificates to sign artifacts. This reduces managing long-lived private keys, yet depends on trust policies, identity issuers, transparency logs, and verifier policies.

Consumers must verify signer identities and source/workflow claims rather than merely checking that an artifact bears a valid signature.

### 8.3. Signing policies

Policies must define:

- Who or which workflow may sign.
- Which artifact types may be signed.
- Which digests may be signed.
- What provenance must exist.
- Which issuers and subjects are accepted.
- When signing must be denied.
- How key or identity compromise is handled.

### 8.4. Separating signing and deploying

Signing services should not deploy artifacts themselves. Deployment services verify signatures and provenance before promoting. Separating these two identities prevents a single credential from both forging trust evidence and deploying artifacts.

## 9. Deployment credentials

Deployment credentials can update production workloads, alter infrastructure, or execute migrations. They are among the highest-impact credentials.

### 9.1. Scoping by target

Restrict deployment identities by:

- Application or service.
- Cluster and namespace.
- Cloud resource group or project.
- Deployment action.
- Artifact repository and release channel.
- Environment and time window.

Never grant `cluster-admin` or cloud administrator to a pipeline that only needs to update one Deployment.

### 9.2. Environment protection

Production deployments should require protected branches/tags, approvals, or environment gates commensurate with risk. Production credentials are issued only after conditions are satisfied.

### 9.3. Migration credentials

Database migrations may require DDL or data-modification privileges. Separate migration credentials from runtime application identities; issue only during migration windows; scope to specific databases/schemas; maintain audits and backup/rollback plans.

### 9.4. Kubernetes deployments

Use dedicated service accounts or workload identities for deploy controllers. RBAC permits updating only required resources inside specific namespaces. Never place a shared admin `kubeconfig` in CI.

### 9.5. Rollback credentials

Rollbacks also require privileges, yet should not be unrestricted credentials. Define rollback actions, verified artifact digests, and target scopes; audit rollbacks like standard release actions.

## 10. Separation of duties and release approvals

Separating duties helps prevent one actor or workflow from creating, signing, and deploying unreviewed changes.

### 10.1. Roles

Potential separation:

- Developer: modifies source.
- Reviewer: reviews code and workflows.
- Release approver: approves releases.
- Publisher: pushes artifacts to registries.
- Signer: signs artifacts.
- Deployer: deploys verified artifacts.
- Security/platform administrator: manages policies and trust.

In small teams, one person may hold multiple roles, yet production releases need suitable compensating controls such as protected branches, signed provenance, independent approvals, or auditing.

### 10.2. Approvals bound to artifacts

Approvals must bind to exact digests, source revisions, environments, and release metadata. Never broadly approve a workflow without knowing which artifact will deploy.

If the artifact changes post-approval, re-evaluation is mandatory. Identical tags do not mean identical contents; new digests must pass corresponding checks and approvals.

### 10.3. Emergency releases

Emergency releases may streamline workflows, yet require dedicated identities, justifications, targets, expiries, and auditing. Conduct post-incident reviews and revoke temporary permissions.

## 11. Release credentials in untrusted events and workflows

A common risk is privileged workflows running code controlled by untrusted contributors or dependencies.

### 11.1. Pull requests from forks

Never grant production secrets to workflows running code from forks or untrusted pull requests. Separate secret-free build/test checks from publish/deploy workflows.

### 11.2. Scripts and build hooks

Dependencies can execute install scripts, build hooks, or plugins inside runners. If runners hold publish tokens or cloud credentials, dependency code can read and misuse them.

Minimize build job privileges; provision credentials only after untrusted dependency processing finishes, or use isolated runners/steps and verified artifact promotion.

### 11.3. Reusable workflows

Review workflows invoked from external repositories. Verify sources, version pinning, permission inheritance, and secret passing. Never forward all secrets to reusable workflows when only a subset is needed.

### 11.4. Self-hosted runners

Self-hosted runners can retain caches, workspaces, and credential residue. Separate runners by trust level; use ephemeral VMs/containers; protect registration tokens; restrict who can assign jobs to runner groups.

### 11.5. Pipeline configurations

Workflow files are code capable of exercising credentials. Protect branches holding workflows, require reviews for permission, secret reference, and deployment target edits. Monitor CI platform policy changes.

## 12. Rotation, expiry, and revocation

Credentials require explicit lifecycles. Rotation is not merely changing a secret string; it requires updating consumers, verifying new credentials, and revoking old ones.

### 12.1. Scheduled and event-driven rotation

Rotate when:

- Scheduled policy expiries arrive.
- Personnel or service owners change.
- Runners, repositories, or endpoints are compromised.
- Secrets may have appeared in logs, artifacts, or caches.
- Signing keys or certificates show signs of compromise.
- Providers require credential replacement.

With short-lived workload identities, rotation occurs naturally through fresh token issuance rather than updating static secrets. Still, issuer keys, trust policies, and signing identities require periodic review.

### 12.2. Rotation workflow

1. Identify credential, owner, consumers, and current permissions.
2. Create new credential with reviewed scope.
3. Update secret stores or trust configurations.
4. Test on a canary job or environment.
5. Verify jobs use the new credential.
6. Revoke the old credential.
7. Confirm no consumers still depend on the old credential.
8. Log audit records and update inventories.

### 12.3. Emergency revocation

When a credential leaks:

- Disable or revoke affected tokens/keys/certificates.
- Block identities or trust relationships capable of minting new credentials.
- Halt suspected compromised workflows or runners.
- Revoke active sessions and temporary credentials where supported by providers.
- Inspect packages, artifacts, releases, and deployments created within the impact window.
- Rotate downstream credentials accessible to the leaked credential.

Do not rotate only the root secret if attackers can still mint fresh credentials via compromised OIDC trust policies or workflows.

### 12.4. Orphaned credentials

When repositories, pipelines, or services are decommissioned, remove related secrets, deploy keys, registry tokens, OIDC trusts, certificates, and signing permissions. Verify no active workflows or runners use the credential before revoking.

## 13. Secret leakage in pipelines

Credentials can leak in numerous places:

- Source code, workflow files, or commit history.
- Build logs, debug traces, and shell history.
- Process arguments or environment dumps.
- Workspaces, temporary files, and runner snapshots.
- Caches, artifacts, and container layers.
- Test reports, crash dumps, and telemetry.
- Pull request outputs or workflow summaries.
- Notifications, chat, or issue comments.
- Reusable workflows and third-party actions.

### 13.1. Secret scanning

Run secret scanning across repositories and commit history. Integrate pre-commit or push protection where appropriate. Scan artifacts, container images, and logs per policy.

Secret scanners may miss custom tokens or encoded credentials. Combine inventories, pattern detection, usage auditing, and least privilege.

### 13.2. Do not merely delete secrets in a new commit

If a credential was committed, it may persist in Git history, forks, clones, caches, or artifacts. Treat the credential as exposed; revoke/rotate first, then remediate history and copies per incident procedures.

### 13.3. Masking is insufficient

Masking only reduces log exposure. Malicious scripts can exfiltrate secrets over the network, encode them, or write them to artifacts. Restrict egress, isolate runners, enforce workflow trust, and limit credential scopes.

## 14. Release provenance and credential chains

Credentials must connect to artifact evidence. A trustworthy release must show which source, builder, workflow, signer, and deployment identity participated.

### 14.1. Provenance

Provenance can record:

- Repository and source revision.
- Workflow identity and run ID.
- Builder identity and runner image.
- Dependency materials.
- Build parameters and toolchains.
- Artifact digests.
- Signing identities and attestations.
- Promotion and deployment records.

Never place secrets or raw tokens inside provenance. Use identity references, key IDs, issuers, and verification results.

### 14.2. Digests and artifact identities

Bind approvals, signatures, scan results, and deployments to digests. Human-readable tags or filenames do not prove contents remain unchanged.

### 14.3. Independent verifiers

Deployment gates should verify signatures, provenance, source branches, builder identities, and policies via independent verifiers. Do not let the build workflow itself self-assert artifact compliance without verified evidence.

## 15. Auditing and monitoring release credentials

### 15.1. Events to record

- Credential creations, issuances, rotations, revocations, and expiries.
- Secret manager read/access events.
- OIDC token requests and cloud role assumptions.
- Repository token and package publish activity.
- Image pushes, tag updates, and artifact deletions.
- Signing requests, signer identities, and digests.
- Release approvals, promotions, and deployments.
- Runner registrations, assignments, and configuration changes.
- Workflow permission, secret reference, and environment protection changes.
- Failed authentications or scope violations.

### 15.2. Context to correlate

Record actor, repository, workflow, run ID, branch/tag, commit, runner identity, environment, target, artifact digest, credential reference, and approvals. Never log raw secrets or tokens.

### 15.3. Anomalous indicators

- Credentials used from unfamiliar runners or workflows.
- Publish tokens used outside release windows.
- Test jobs requesting deploy or signing permissions.
- OIDC roles assumed from unexpected branches or repositories.
- Packages or images published without release approvals.
- Signing requests from unfamiliar builder identities.
- Sudden spikes in secret manager accesses.
- Persistent runners appearing on unowned projects.
- Release tags overwritten or digests altered.
- Deployments using artifacts lacking valid provenance or signers.

### 15.4. Protecting audit logs

Ship audit logs to centralized systems that runners and release identities cannot edit/delete. Restrict log access, configure retention, and alert on audit stream interruptions.

## 16. Release credential inventory

Inventories must cover both static secrets and identities capable of issuing temporary credentials.

### 16.1. Recommended fields

| Field | Purpose |
|---|---|
| Credential ID | Secret-free reference |
| Type | Token, API key, SSH key, certificate, OIDC role, or signing identity |
| Owner | Accountable team or service |
| Purpose | Read, publish, sign, promote, or deploy |
| Issuer | Issuing system |
| Subject/workload | Repository, workflow, runner, or service |
| Scope | Repository, package, cloud resource, cluster, or namespace |
| Environment | Development, staging, or production |
| Storage | Secret manager, CI store, KMS, or HSM reference |
| Lifetime | Issue time, expiry, and rotation interval |
| Consumers | Consuming workflows, jobs, and services |
| Approval | Approval conditions |
| Audit source | Where activity is logged |
| Last used | Most recent usage |
| Revocation | How to disable/revoke |
| Status | Active, expired, revoked, or orphaned |
| Last reviewed | Most recent review date |

### 16.2. Inventory example

~~~yaml
release_credential:
  id: prod-deploy-oidc-role
  type: oidc_federated_workload_identity
  owner: platform-release
  purpose: deploy-invoice-api
  issuer: https://ci.example.internal
  subject_constraints:
    repository: payments/invoice-api
    ref: refs/tags/v*
    environment: production
  audience: cloud-deployment
  scope:
    project: production-apps
    namespace: billing
    actions:
      - update_deployment
      - read_rollout_status
  lifetime: job_scoped
  storage: no_static_secret
  approval: protected_environment
  status: active
~~~

Values are illustrative only. Actual trust policies must use claims and syntax supported by the CI issuer and cloud provider; tag wildcards must be restricted by protected tag rules.

### 16.3. Reconciling the inventory

Periodically reconcile the inventory against:

- CI secret stores and variable groups.
- Repository deploy keys and access tokens.
- Cloud IAM roles, service principals, and federated credentials.
- Registry robot accounts and publish tokens.
- KMS/HSM signing identities.
- Runner groups, self-hosted agents, and reusable workflows.
- Deployment controllers and database migration users.
- Audit logs and last-used metadata.

Do not list only secret stores. A federated role storing no static secret is still a credential path requiring an owner, scope, trust policy, and review.

## 17. Secure release credential design workflow

### Step 1: Enumerate release steps

Map from source checkout through deploy and rollback. Record required credentials, targets, and owners at every step.

### Step 2: Select dedicated identities

Create identities by job, repository, environment, and duty. Separate read, publish, sign, and deploy.

### Step 3: Prefer short-lived credentials

Use OIDC federation, workload identities, or short-lived certificates where appropriate. If static secrets are unavoidable, store them in secret managers with scoped permissions.

### Step 4: Protect workflows and runners

Separate untrusted jobs from privileged jobs, use ephemeral runners, pin actions, and review permissions.

### Step 5: Restrict permissions

Grant only needed resources/actions. Enforce protected environments, approvals, and branch/tag policies for production.

### Step 6: Protect signing and artifacts

Place private keys in KMS/HSM or signing services; sign digests and provenance; prevent runners from extracting keys unrestricted.

### Step 7: Verify prior to deployment

Verifiers validate digests, signatures, provenance, scan policies, and approvals. Deployment identities run only after gates succeed.

### Step 8: Audit, rotate, and revoke

Log credential usage, inventory periodically, test rotations, and maintain emergency revocation procedures.

## 18. Release credential security testing

Test only authorized repositories, runners, cloud accounts, and release environments. Use test credentials and harmless artifacts; never attempt out-of-scope production publishes or deploys.

### 18.1. Test matrix

| Category | Scenario | Expected outcome |
|---|---|---|
| Scope | Read token attempts to publish package | Denied |
| Repository isolation | Repo A token accesses Repo B | Denied |
| Environment separation | Dev workflow requests production role | Federation/policy denies |
| OIDC subject | Token from fork or disallowed branch | Does not receive role |
| Audience | Token with wrong audience | Provider rejects |
| Workflow permissions | Test job requests write/deploy | Permission not granted |
| Pull requests | Fork PR accesses production secrets | Secrets not provisioned |
| Runner isolation | Untrusted job reads release job workspace/cache | Inaccessible |
| Secret masking | Secret printed or encoded in logs | Absent; job handled per policy |
| Caches | Cache containing credentials shared | Policy prevents cache leakage |
| Registry | Publisher writes outside namespace | Denied |
| Tag immutability | Release tag overwritten | Registry blocks |
| Signing | Unfamiliar workflow requests digest signing | Signing service denies |
| Signature verification | Artifact signed by untrusted signer | Deployment gate rejects |
| Provenance | Source/builder mismatches policy | Deployment gate rejects |
| Approvals | Production deploy lacks approval | Deploy credential withheld |
| Deployment scope | Identity deploys into another namespace | Denied |
| Rotation | Old credential used post-rotation | Denied after revocation |
| Revocation | Exposed credential | Cannot mint or continue using credential |
| Orphan cleanup | Deleted repository leaves active token | Reviewed and revoked |
| Auditing | Publish/sign/deploy events | Traceable to workflow and identity |

### 18.2. Testing effective permissions

Verify actual policies using test principals and audit events. Do not merely read YAML configs or secret store UIs; prove credentials cannot execute out-of-scope actions.

### 18.3. Incident drill testing

Rehearse leaked publish tokens, suspected compromised signing identities, or hijacked runners. Measure detection, revocation, impact scoping, and deployment blocking times.

## 19. Responding to exposed release credentials

When credential exposure or pipeline compromise is suspected:

1. Identify credential reference, issuer, owner, scope, and discovery timestamp.
2. Halt suspected compromised workflows or runners.
3. Revoke affected tokens, keys, certificates, or trust relationships.
4. Block workflows from minting fresh credentials via federation if trust paths are compromised.
5. Identify accessible repositories, packages, images, releases, and cloud resources.
6. Inspect publish, tag, signing, promotion, and deployment events across the impact window.
7. Verify digests, signatures, provenance, and source revisions of affected artifacts.
8. Quarantine suspicious artifacts and block new deployments.
9. Rotate downstream credentials accessible to the exposed credential.
10. Restore runners and workflows from verified sources.
11. Release clean artifacts, sign, and promote per procedure.
12. Review trust policies, permissions, secret stores, and audit gaps.

If signing keys leaked, do not merely issue a new key. Identify every signature created during the impact window, revoke signer trust per policy, and require verifiers to reject compromised artifacts.

## 20. Common mistakes

- **Using one token pipeline-wide:** one compromised job can publish and deploy.
- **Storing long-lived cloud access keys in CI:** raises leak risk and complicates time-bounding.
- **Trusting OIDC issuers without restricting subjects:** untrusted workflows can assume production roles.
- **Granting secrets to fork pull requests:** untrusted code can exfiltrate credentials.
- **Using persistent runners for privileged jobs:** credential residue and workspaces can be reused.
- **Granting all workflows write permissions:** test jobs can alter repositories or releases.
- **Running dependency scripts with publish permissions:** compromised dependencies can steal tokens.
- **Placing signing keys on runners:** keys can be read or used unintentionally.
- **Checking tags alone:** mutable tags can point to different artifacts.
- **Ignoring provenance:** unclear which source and builder produced artifacts.
- **Trusting masking as sufficient:** secrets can still be exfiltrated or encoded.
- **Failing to separate migration credentials:** regular jobs or apps can alter production schemas.
- **Lacking revocation workflows:** exposed tokens continue working.
- **Omitting federated identities from inventories:** roles lacking static secrets still grant permissions.
- **Failing to revoke orphaned credentials:** retired repositories retain publish or deploy permissions.

## 21. Design and operations checklist

Before releasing software, verify:

- [ ] Credential inventory and owners exist for every release step.
- [ ] Read, publish, sign, promote, and deploy use separated permissions.
- [ ] Short-lived credentials are preferred; static secrets have clear justification.
- [ ] OIDC trust restricts issuer, audience, subject, repository, ref, and environment.
- [ ] Workflow permissions are declared at minimum.
- [ ] Fork pull requests and untrusted branches receive no production secrets.
- [ ] Release runners are isolated and ephemeral where appropriate.
- [ ] Actions, reusable workflows, plugins, and tools are version-pinned.
- [ ] Secrets are provisioned only to required steps.
- [ ] Logs, artifacts, caches, and workspaces contain no credentials.
- [ ] Registry tokens restrict namespaces and separate read/push/delete.
- [ ] Release tags and artifact digests are protected.
- [ ] Signing keys reside in protected KMS/HSM or signing services.
- [ ] Signing policies verify builders, workflows, and artifact digests.
- [ ] Deployment verifiers check signatures, provenance, and approvals.
- [ ] Production identities access only required targets and actions.
- [ ] Database migration credentials are separated from runtime.
- [ ] Approvals bind to artifact digests and environments.
- [ ] Credentials have expiries, rotation, revocation, and owners.
- [ ] Audits log issuance, usage, publish, sign, promote, and deploy.
- [ ] Procedures exist for leaked tokens/keys and compromised runners.
- [ ] Orphaned credentials are periodically discovered and revoked.

## 22. Practical example: releasing an image to production

Suppose a team develops an invoice API. The pipeline builds container images, pushes to a private registry, signs images, and deploys to production Kubernetes.

### 22.1. Build and test

1. Pull requests run on ephemeral runners without production secrets.
2. Workflows hold read-only permissions for source and dependencies.
3. Dependencies are pinned and fetched from approved registries.
4. Builds generate image digests, SBOMs, and provenance.
5. Test jobs hold no publish or deploy permissions.

### 22.2. Publish and sign

1. Protected release tags trigger the publisher workflow.
2. OIDC tokens are issued with subjects bound to repository, ref, and release workflow.
3. Cloud/registry policies permit pushing only to the `invoice-api` repository.
4. Signing services verify builder identities and provenance before signing digests.
5. Audit logs record digest, signer identity, and workflow run.

### 22.3. Promote and deploy

1. Release approvers confirm digests and scan results.
2. Promotion jobs advance identical digests to release channels.
3. Protected production environments require approvals.
4. Deployment jobs receive OIDC tokens with audiences and subjects dedicated to production.
5. Deployment identities update only Deployments within the `billing` namespace.
6. Admission policies verify signatures and provenance before Pods run.

### 22.4. Testing

- Fork pull requests receive no publisher or deployer tokens.
- Dev workflows cannot assume production roles.
- Publishers cannot delete packages or write to other namespaces.
- Signing services reject digests lacking valid provenance.
- Deployment gates reject images lacking trusted signers.
- Deployment identities cannot modify ClusterRoles or other namespaces.
- Expired tokens cannot be reused.
- Audits link source commit, workflow run, digest, signer, approval, and deployment.

This example separates credentials by stage and ties deployment authority to verified artifacts. When a build job or dependency is compromised, attackers do not automatically gain publish, signing, and production deploy privileges.

## 23. Self-check questions

1. Which identity and secret types comprise release credentials?
2. Why must read, publish, sign, and deploy credentials be separated?
3. What risks does OIDC federation reduce, and what controls remain necessary?
4. Why should pull requests from forks not receive production secrets?
5. Through which paths can persistent runners expose credentials?
6. How should signing keys be protected and used?
7. Why must approvals bind to artifact digests?
8. When credentials leak, why must trust policies capable of issuing new credentials also be checked?
9. What information should inventories record without storing raw secrets?

Release credentials form the privileged bridge connecting source code, build systems, registries, signing services, and production. Secure design uses dedicated per-duty identities, short-lived credentials, tightly conditioned OIDC trusts, isolated runners, least privilege, and separation across publish, sign, promote, and deploy. When credentials are inventoried, audited, and backed by rotation/revocation processes, organizations limit the risk of compromised workflows or runners turning into malicious production release paths.
