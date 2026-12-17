# Separating Verification Identities from Publishing Identities

In `DEVSECOPS_PIPELINE_SECURITY`, source verification jobs and artifact publishing jobs serve two distinct purposes and therefore must not share a single broad-privilege identity. Verification jobs typically execute code, scripts, and dependencies that may originate from pull requests or untrusted sources. Publishing jobs, by contrast, hold privileges to write packages, push images, sign releases, or create official versions. If a verification job holds publishing credentials, a malicious change in code or test tooling can use those privileges to publish unapproved content.

Secure design separates **verification identities** from **publishing identities**. Verification identities only read source code and write results to a restricted temporary area. Publishing identities are granted only to a separate job after source, artifacts, security gates, and release conditions have been verified. Separation must be enforced at the authorization system, registry, and target system; putting two different names in YAML does not create two security boundaries if both still use the same token or service account.

## 1. What is an identity in a pipeline?

An identity is the entity another system uses to authenticate a request and decide which permissions to allow. In CI/CD, an identity may be a platform-issued token, service account, cloud role, workload identity, machine account, or registry credential. A job may use multiple identities across its lifecycle, but each identity must be tied to a specific purpose and scope.

| Identity | Purpose | Typically required permissions | Permissions to avoid |
|---|---|---|---|
| Checkout/verify identity | Fetch source code and run tests, lint, scans | Read repository and download permitted dependencies | Branch write, official package write, release signing, or production access. |
| Build identity | Produce candidate artifacts and record build metadata | Read source, use builder, and write to run/repository-scoped temporary artifact storage | Overwriting official releases or deploying to production. |
| Verification identity | Validate digest, provenance, signature, and security gates | Read artifacts and evidence, read policy | Modifying artifacts, granting self-exceptions, or deploying. |
| Publishing identity | Push verified artifacts to official registries/packages | Write to exact assigned namespace/repository, create releases or sign within assigned scope | Reading arbitrary secrets, modifying source code, or accessing unrelated production resources. |
| Deployment identity | Update workloads in a specific environment | Deploy exact application/namespace/project and read published artifacts | Writing packages, altering CI policies, or administering the entire cloud account. |
| Runner management identity | Register, configure, and update runners | Manage exact assigned runner pool and configuration | Using as an application job credential or sharing with untrusted jobs. |

Not every pipeline needs all of the above separated into independent accounts. However, permissions with different impact levels must be separated in terms of controls. At minimum, jobs processing untrusted inputs must never hold credentials capable of publishing or deploying artifacts.

## 2. Why verification and publishing identities must be separated

Verification jobs commonly execute content modifiable by contributors: application code, tests, build scripts, dependency hooks, plugins, or pipeline configurations. When code runs on a runner, it can access any credentials and resources visible to the job. If that same job holds official registry write privileges, a flaw in tests or build scripts can turn into unauthorized release capability.

Separating identities limits blast radius:

- Code from pull requests can be verified without receiving package write or production privileges.
- Publishing credentials appear only in a job with its own definition and owner, after conditions are satisfied.
- Revoking or rotating publishing credentials does not disrupt read access for all verification jobs.
- Registry and audit logs clearly distinguish which identity produced, verified, and published an artifact.
- A token compromised in a verify job does not automatically let an attacker replace official releases.

Separating identities also supports separation of duties. The person or job producing an artifact should not unilaterally decide that the artifact qualifies for release when the process requires independent verification. A dedicated validation job, external policy outside the repository, or environment approvals can determine whether publishing permissions are granted.

## 3. Permission design principles

### Least privilege by action

Each identity receives only the permissions required for its specific action. For instance, a verify identity may read the repository and write scan reports; a publish identity writes only to one package/repository; a deploy identity modifies workloads only in one namespace. Avoid using an administrative token to simplify configuration.

Permission scope should be constrained across multiple dimensions:

- **Resource:** specific organization/repository, package, registry namespace, cloud project, cluster, or namespace.
- **Action:** read, write, publish, sign, deploy, or approve; do not bundle into admin privileges unless required.
- **Source:** permitted organization/repository, workflow identity, branch/tag, or commit.
- **Environment:** dev, staging, and production have separate identities or roles.
- **Time:** credentials exist only for the needed duration and expire after the job.
- **Context:** event type, runner pool, policy outcome, and approval can serve as conditions for granting permissions.

### Identities per job and environment

Do not grant credentials at the workflow level when only one job needs them. Verification jobs must not inherit the publish job's write permissions. Likewise, production deployment permissions must not exist in build jobs or staging deploy jobs. If the platform uses default or inherited permission mechanisms, inspect effective permissions after applying all configuration layers.

### Short-lived credentials

Prefer workload identity federation or short-lived token issuance over long-lived access keys stored in a secret store. Short-lived credentials shrink the abuse window upon exposure and can be bound to workflow identity, repository, ref, audience, and environment. Short lifetime does not replace least privilege: a token holding admin rights for a few minutes can still cause major damage.

### Do not share secrets across trust domains

Do not store publishing credentials in runner images, workspaces, caches, artifacts, or global environment variables. Do not pass tokens through outputs between jobs or write them to files for later jobs to read. Let the identity provider or platform issue separate identities only to authorized jobs when needed.

## 4. Workflow with separated identities

A typical flow includes build/verify, validation, and publishing. Artifacts move between steps via content identifiers and evidence, not by passing credentials from one job to another.

```mermaid
flowchart TD
    Source[Repository and commit] --> Verify[Verify job<br/>Read-only identity]
    Verify --> Candidate[(Candidate artifact<br/>run-scoped temporary area)]
    Verify --> Evidence[Checks and build metadata]
    Candidate --> Validate[Validation job<br/>Read-only identity]
    Evidence --> Validate
    Validate --> Decision{Digest, provenance,<br/>gate, and source valid?}
    Decision -->|No| Block[Block and record evidence]
    Decision -->|Yes| Approval[Release approval<br/>if required by policy]
    Approval --> Publish[Publish job<br/>Registry write identity]
    Publish --> Release[(Official registry)]
    Release --> Deploy[Deploy job<br/>Environment-scoped identity]
    Deploy --> Target[Target system]
    Verify -.-> Audit[Audit log]
    Validate -.-> Audit
    Publish -.-> Audit
    Deploy -.-> Audit
```

The verify job produces candidate artifacts and records commit, workflow, run ID, builder identity, and digest. The validation job reads artifacts and evidence to verify validity. Only when the gate decision passes does the publish job receive registry write credentials. The deploy job then uses a dedicated identity to deploy the published digest.

On some platforms, build and verify may reside in the same workflow or job graph. What matters is that jobs processing untrusted code never see publishing credentials, and authorization decisions occur at a boundary that the untrusted job cannot alter or spoof.

## 5. Binding workload identity to trusted sources

Workload identity federation lets a job obtain a token from the CI platform and exchange it for cloud provider or registry credentials without storing long-lived keys. The target system verifies the token and enforces a trust policy. Trust configuration must be tightly constrained; otherwise, any workflow in the organization could request publish permissions.

Attributes typically checked:

| Attribute | Policy question |
|---|---|
| Issuer | Which trusted CI platform or identity provider issued the token? |
| Audience | Is the token issued for the exact intended registry/cloud service, or could it be used elsewhere? |
| Subject | Is the identity bound to the exact repository, workflow, ref, or environment? |
| Repository/organization | Is it restricted to the exact organization and repository authorized to release? |
| Ref/branch/tag | Are only protected branches or release tags accepted? |
| Workflow identity | Is it constrained to a specific reviewed workflow or reusable workflow? |
| Environment | Can production roles be requested only after environment approval? |
| Token lifetime | Do the token and exchanged credential lifetimes match job duration? |
| Permissions | Does the target role hold only the required package write or target resource deploy privileges? |

Do not bind solely by repository name if any workflow in the repository can modify or request tokens. For publish jobs, examine workflow path/identity, ref, environment protection, and workflow modification permissions together. If a pull request author can edit a workflow and run it within the same trust context as the publish job, trust conditions are insufficiently strict.

## 6. Conceptual configuration example

The following YAML illustrates granting separate permissions per job. This is a conceptual configuration; actual syntax and fields must follow your CI/CD platform and identity provider.

```yaml
jobs:
  verify:
    runs_on: isolated_untrusted_runner
    permissions:
      repository: read
      candidate_artifact: write
      package_registry: none
      production: none
    secrets: none
    steps:
      - checkout_source
      - build_test_and_scan
      - upload_candidate_with_digest

  validate_release:
    needs: [verify]
    runs_on: controlled_verification_runner
    permissions:
      repository: read
      candidate_artifact: read
      provenance: read
      package_registry: none
    checks:
      - source_ref_is_protected
      - all_required_gates_passed
      - artifact_digest_matches_attestation
      - builder_identity_is_accepted

  publish:
    needs: [validate_release]
    condition: validate_release == "PASS"
    environment: release
    runs_on: isolated_publisher
    permissions:
      package_registry: write_specific_package
    identity: federated_publish_identity
    token_lifetime: short
    input: verified_artifact_digest

  deploy_production:
    needs: [publish]
    condition: production_approval_and_policy_passed
    environment: production
    runs_on: isolated_deployer
    permissions:
      production_target: deploy_specific_service
    identity: federated_production_identity
    token_lifetime: short
    input: published_artifact_digest
```

The example shows verify lacking registry or production permissions; validate reading only artifacts and provenance; publish holding write access to a specific package; deploy holding access to a specific production service. Verify that the platform actually enforces these permissions on the provider side. A custom `identity` field in YAML provides no security value unless backed by real issuer, subject, audience, and role policies.

## 7. Candidate artifact write permissions vs. publish permissions

Candidate artifacts need a storage area separate from the official registry. The temporary area can allow build jobs to write scoped by repository/run ID, but those jobs must not replace release tags or overwrite published artifacts. Validation jobs hold read permissions for candidate artifacts and related evidence; publish jobs take the verified digest and write to the official namespace.

| Activity | Recommended identity | Controls |
|---|---|---|
| Upload candidate artifact | Build identity | Temporary namespace; write scoped per run/repository; cannot write releases. |
| Read artifact for validation | Verification identity | Read-only; verifies digest, build source, provenance, and policy. |
| Sign or release | Signing/publish identity | Dedicated credential; issued only after gate; signs exact digest and logs audit. |
| Push official package/image | Publish identity | Writes to specific package; immutable tags where appropriate; no deploy permissions. |
| Deploy | Environment deploy identity | Permissions for exact environment and service; accepts only published digests. |

If the platform lacks a separate temporary artifact area, use a staging repository/package or storage with per-run ACLs. Do not share write credentials between staging and production if separation is possible. Tags are not immutable identifiers; publish/deploy jobs should identify content by digest, treating tags only as reference labels.

## 8. Insecure design patterns

### One token used for build, publish, and deploy

A single secret exposed to the entire workflow simplifies setup but allows every step to exercise peak privileges. If tests or build scripts are compromised, the token can be extracted and used to write packages or deploy. Separate tokens/roles by job and issue only when needed.

### Long-lived credentials stored on runners

Cloud or registry keys stored in profiles, configuration files, or runner images can persist after a job and be read by other jobs. Use federation/short-lived tokens, avoid writing to disk, and destroy/revoke after work completes. If a credential may have existed on a compromised runner, treat it as exposed and rotate it.

### Checking only branch names in trust policies

Conditions based solely on branch name may be insufficient to verify source, repository, workflow, or requester identity. Verify issuer, subject, repository, workflow, ref, and environment per identity provider capabilities. Protected branches must also be guarded against unauthorized workflow modifications.

### Verify job holding official registry write permissions

If verify both runs pull request code and writes official packages, untrusted code can directly impact releases. Move write privileges to a dedicated publish job that accepts artifacts solely by digest after gates and provenance pass.

### Publish job rebuilding source code

If publish checks out the current branch again and rebuilds, the artifact can differ from the tested version due to changed commits, dependencies, toolchains, or environment. Publish should consume the verified candidate artifact by digest. If rebuilding is unavoidable, rerun checks and generate fresh provenance before granting write access.

### Sharing identities between staging and production

A role capable of deploying to all environments expands blast radius when a token is exposed. Use separate roles, separate trust policies, and separate approvals for production. Never expose production credentials to staging or pull request verification jobs.

## 9. Operational controls and credential lifecycle

Separated identities must be managed across their entire lifecycle:

1. **Create:** only authorized owners create service accounts, roles, or trust relationships; names and purposes must be explicit.
2. **Configure:** restrict resources, actions, sources, audiences, environments, and lifetimes; grant no broad defaults.
3. **Issue:** only jobs meeting conditions receive tokens; prefer short-lived tokens and federated identities.
4. **Use:** record identity, job/run ID, resource, and action; never write tokens into logs or artifacts.
5. **Revoke:** tokens expire after the job; revoke trust or roles when a workflow/repository is no longer authorized to release.
6. **Review:** periodically audit unused roles, excessive permissions, overly broad subjects, and ownerless accounts.
7. **Respond:** upon suspected token exposure, revoke associated identities, inspect registry/cloud activity, and verify affected artifacts.

Do not rely solely on deleting a secret from the CI store to terminate a credential. Previously issued tokens may remain valid until expiration or provider-side revocation. Response procedures must check both token issuance and target resource access.

## 10. Auditing identities and actions

To prove permissions are properly separated, correlate CI platform logs with identity provider, registry, and target system logs. Useful fields include:

| Evidence | Fields to retain |
|---|---|
| Workflow/job | Repository, workflow identity, event, ref, commit SHA, run ID, and job ID. |
| Token/identity issuance | Issuer, subject, audience, assumed role, issuance time, lifetime, and verification result. |
| Permission decision | Policy/trust rule version, matched conditions, and granted permission scope. |
| Registry action | Identity, package/repository, digest, tag, push/sign/delete operation, and timestamp. |
| Deployment action | Identity, environment, service/resource, digest, approver, and outcome. |
| Revocation/exception | Revoked credential or trust, reason, executor, exception details, and expiration. |

Logs should be centralized with restricted write access and tamper resistance against jobs. Alert when a verify identity attempts to write to an official registry, a publish identity is requested from an unauthorized ref, a production role is used outside expected workflows/environments, or a token is used past job completion.

## 11. Responding when an identity is exposed or misused

If a verification credential is discovered holding publish privileges, or a publish identity is used outside authorized conditions, address both permissions and artifacts:

1. Stop affected jobs or workflows and temporarily disable abused trust policies/roles as needed.
2. Revoke active tokens, delete or rotate long-lived credentials, and check provider sessions/token exchanges.
3. Identify repositories, workflows, runners, jobs, and time windows potentially impacted.
4. Inspect registry/cloud audit logs for overwritten packages, new artifacts, signatures, or anomalous deployments.
5. Compare digests and provenance of published artifacts; revoke or replace untrusted releases.
6. Restore trust policies and least privilege; re-separate verify, publish, and deploy identities.
7. Retest the release pipeline with fresh tokens and retain evidence of scope, root cause, and corrective actions.

Rotating tokens does not automatically render already-replaced artifacts safe. Verify published contents and target system state within the same time window.

## 12. Implementation checklist

- [ ] Verification jobs lack official package/release write or production deploy permissions.
- [ ] Verify, validate, publish, and deploy identities have task-specific permission scopes.
- [ ] Candidate artifacts are stored in a temporary area; publish writes only to its assigned official namespace.
- [ ] Publish consumes artifacts by verified digest rather than rebuilding from mutable branches.
- [ ] Trust policies constrain issuer, audience, repository, workflow, ref, and environment appropriately.
- [ ] Tokens are short-lived; credentials are never stored in images, workspaces, caches, outputs, or artifacts.
- [ ] Registry write roles hold permissions only on specific packages/repositories; deploy roles hold permissions only on specific environments/services.
- [ ] Production has separate approvals and identities; verify/staging jobs cannot access production credentials.
- [ ] Validation jobs can read provenance and gate results, but cannot modify artifacts or grant self-exceptions.
- [ ] Logs correlate run ID, identity issuance, registry actions, artifact digests, and deployments.
- [ ] Alerts exist for identity misuse alongside credential/trust revocation procedures.
- [ ] Tested negative scenarios where verify token attempts to publish, publish runs from wrong ref, and deploy runs without approval; all are denied.

Separating verification identities from publishing identities limits the authority of code executed inside pipelines and creates clear evidence of which person or workload performed each action. When publish jobs receive short-lived credentials only after artifacts, provenance, and security gates are verified, a flaw in a verification step is far less likely to turn into unauthorized release capability.
