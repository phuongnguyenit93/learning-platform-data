# Least Privilege and Blast-Radius Reduction Principles

In the `DEVSECOPS_PIPELINE_SECURITY` module, securing a CI/CD pipeline means controlling access rights and trust boundaries end to end from source code, workflow definitions, runners, dependencies, and secrets to artifacts and deployment environments. Each step should hold only the permissions needed to perform its exact task, over the exact resource scope, and for the shortest possible duration. When one step is compromised or misconfigured, its permissions must be narrow enough to bound the damage.

These two principles are tightly coupled:

- **Least privilege:** an identity is allowed to perform only necessary actions on defined resources. Default deny; permissions are granted explicitly, conditionally, and temporarily.
- **Blast-radius reduction:** limits which systems, data, accounts, and environments an incident can affect. Separate identities, jobs, runners, secrets, artifacts, and environments so a compromise in one area does not automatically spread to others.

For example, a job running unit tests from a pull request only needs to read source code and execute tests. That job does not need permission to publish packages, access production secrets, or deploy to a production cluster. If test code is modified to steal a token, a repository read-only token substantially limits the fallout.

## 1. Permission Model in a Pipeline

Permissions for a CI/CD step should be defined around five questions:

1. **Who?** Which identity performs the action: user, workflow, job, runner, service account, or workload identity?
2. **What?** Which actions are permitted: reading code, downloading dependencies, building artifacts, signing builds, publishing packages, or deploying?
3. **On which resources?** Which specific repository, branch, registry, artifact, namespace, cloud project, or environment?
4. **Under what conditions?** Only from a protected branch, approved workflow, valid release tag, approved environment, or trusted event source?
5. **For how long?** How long does the token live, when are permissions revoked, and is the session destroyed once the job ends?

Do not collapse these answers into one shared token for the entire pipeline. A single workflow can run multiple jobs at different trust levels; each job needs its own identity and permissions. For example, a test job must not inherit registry write access just because a later build job needs that permission.

```mermaid
flowchart LR
    A[Pull request / source code] --> B[Checks and tests<br/>read permission]
    B --> C[Build from trusted branch<br/>artifact creation permission]
    C --> D[Immutable artifact<br/>digest + provenance]
    D --> E[Security gate and approval]
    E --> F[Deploy job<br/>short-lived identity]
    F --> G[Target environment]
    style A fill:#fff4e5,stroke:#b7791f,color:#332
    style B fill:#e8f1ff,stroke:#4776b8,color:#123
    style C fill:#e8f1ff,stroke:#4776b8,color:#123
    style D fill:#e9f7ef,stroke:#39845a,color:#132
    style E fill:#f4edff,stroke:#8060aa,color:#213
    style F fill:#fce8e8,stroke:#b65a5a,color:#321
    style G fill:#fce8e8,stroke:#b65a5a,color:#321
```

The diagram illustrates trust boundaries that must be enforced through permissions, identities, and policies. Splitting a pipeline into multiple jobs is meaningful only when permissions are actually separated; if every job uses the same credential with administrative privileges, the boundaries in the diagram provide no real protection.

## 2. Designing Permissions by Stage

| Stage | Typically Needed Permissions | Permissions to Separate or Deny |
|---|---|---|
| Pull request ingestion and code checks | Read repository, run tests, read necessary configs | Production secrets, writing to protected branches, package publishing, deployment |
| Dependency and security checks | Read manifests, lockfiles, source code; submit results to scan system | Source write, registry admin rights, deployment credentials |
| Build | Read source and dependencies; write to the run's artifact staging area | Direct production write, cloud admin rights, unrelated secrets |
| Signing and provenance generation | Sign only the specific artifact of the identified build run | Signing arbitrary artifacts, editing source, modifying verification policies |
| Package publishing | Write only to the permitted package/namespace and version | Writing to all packages, deleting packages, whole-registry admin rights |
| Deployment | Access only the target environment and target resources | Account-wide admin rights or shared permissions between dev and production |

This matrix is a starting point. Exact permissions also depend on the CI platform, source control system, registry, and cloud provider. Inspect the effective permissions of tokens after applying configurations; permission labels in a workflow file do not guarantee permissions are properly restricted.

### Separating Permissions at the Workflow and Job Levels

- Set default permissions to the lowest level the platform supports. If a workflow only reads source code, declare read access explicitly and do not enable broad write permissions.
- Grant additional permissions strictly on the exact job that requires them. For instance, only the attestation job gets attestation write permission; only the deploy job requests workload identity for the target environment.
- Never pass a prior job's token to a downstream job via outputs, artifact files, caches, or environment variables. Downstream jobs should acquire their own identities under their own policies.
- Restrict `GITHUB_TOKEN` or equivalent token permissions by repository, event, branch, and action. On other platforms, apply the same principle to job tokens, project tokens, and pipeline identities.
- Separate read, write, delete, admin, and approval permissions. Package write permission does not imply package delete permission; deploy permission does not imply permission to modify IAM configurations.

### Controlling Workflow Trigger Sources

A workflow's trust level depends on the event that triggered it. Code inside pull requests—especially from forks or untrusted contributors—must be treated as untrusted input. An edit to a workflow file can also change how tokens are used.

- For pull requests from forks, grant no secrets and no write tokens. Keep permissions at minimal read access and assume tested code may attempt network exfiltration.
- Require reviews for changes to workflows, build scripts, deploy scripts, policies, and permission configs. Use branch protection, CODEOWNERS, or equivalent mechanisms so only responsible owners approve sensitive changes.
- Avoid workflow patterns where a privileged workflow triggered by a pull request checks out and executes code supplied by the pull request. On GitHub Actions, be especially cautious with `pull_request_target`: this event runs in the target repository's context and can carry higher permissions or secrets than standard pull requests.
- Allow release jobs to run only from protected branches or tags. Check repository, ref, event, and workflow identity in credential-issuance conditions, rather than relying solely on a displayed branch name.
- Never interpolate user-controlled data directly into expressions or shell commands. Pass data into safe inputs, validate formats, and prevent its contents from executing as commands.

## 3. Limiting Runner Permissions and Scope

Runners execute the code selected by the pipeline, making runners a critical security boundary. If an untrusted job can hijack a shared runner, read another job's working directory, or steal credentials stored on the host, workflow-level token restrictions are insufficient.

**Prefer single-use runners or ephemeral execution environments.** Provision a runner for a job and delete or rebuild it once the job finishes. If self-managed runners must be used, wipe workspaces, processes, credentials, temporary files, and cache state before reuse; cleanup must be verifiable and not rely solely on scripts that the just-completed job could tamper with.

Practical measures:

- Separate runners by trust level: fork or untrusted pull request jobs must not run on runners with access to internal networks, admin hosts, or production credentials.
- Separate runner pools by repository, project, or environment where needed. Never let a low-trust repository share runners with repositories holding critical release permissions.
- Do not mount the Docker socket, host filesystem, or privileged devices into routine jobs. Those privileges can turn container access into host control.
- Restrict network egress and ingress. Open connections only to required source control, registries, scanning services, and APIs; monitor connections to metadata endpoints, management networks, and unexpected addresses.
- Use minimal, patched runner images with controlled provenance. Pin critical tool versions; remove unnecessary compilers, package managers, credential helpers, and daemons.
- Never bake cloud credentials, SSH keys, or long-lived registry tokens into runner images, user profiles, host variables, or shared directories.
- Partition caches by repository, branch, and trust level. Never let untrusted jobs write caches consumed unverified by trusted release jobs. Caches are data susceptible to poisoning, not provenance evidence.

Where ephemeral runners are not yet feasible, treat cross-job persistence as an active risk: reduce runner privileges, segment pools, restrict network access, and schedule regular host rebuilds. Document exceptions and accountable owners clearly.

## 4. Managing Secrets and Short-Lived Identities

Secrets are often shortcuts across the boundary between CI and production. A secret that is overly broad, long-lived, and injected into many jobs raises both exposure likelihood and blast radius.

Apply these principles:

1. **Grant no secrets to steps that do not need them.** Testing, linting, and pull request checks can usually run without deployment or release credentials.
2. **Scope by environment and resource.** Staging credentials may access only staging; publish tokens may write only to specific packages; deploy service accounts may act only on designated namespaces or projects.
3. **Prefer short-lived credentials.** Use OIDC or workload identity mechanisms to exchange job identity for short-lived tokens. Constrain trust policies by issuer, audience, repository, branch, environment, and workflow identity as appropriate. Do not trust every token issued from the same organization.
4. **Never pass secrets through artifacts or logs.** Avoid printing environment variables, authentication parameters, and credential file contents to the console. Never place secrets into caches, build files, container images, or diagnostic dumps.
5. **Control visibility and inheritance.** Log masking is only a helper layer; it does not prevent malicious code from exfiltrating secrets over the network or transforming values to evade masking. Restrict where secrets are injected and who can edit workflows using secrets.
6. **Rotate and revoke.** Maintain owners, lifetimes, usage logs, and revocation procedures for suspected exposure. Any remaining long-lived credentials must have justification, narrow scope, and a replacement plan.

Example: instead of storing a cloud access key in a repository secret shared across all workflows, configure the cloud provider to trust only the identity of the deploy job on a protected branch and the `production` environment. A test job fails the policy conditions and cannot exchange an OIDC token for production access, even if it knows the cloud provider endpoint.

## 5. Protecting Dependencies, Actions, and Build Tools

Third-party dependencies and actions run inside the same environment as the pipeline. A hijacked package or malicious action can read tokens and secrets held by the job.

- Lock dependency versions with lockfiles and inspect lockfile diffs during reviews. For critical actions, plugins, and container images, prefer immutable references such as commit SHAs or digests over mutable tags.
- Use only approved package and action sources. Registry proxies, namespace allowlists, and new-package review workflows help reduce the risk of pulling spoofed dependencies.
- Scan for vulnerabilities, licenses, and anomalous dependencies; evaluate severity, exploitability, and component exposure. Establish security gates with policy owners, remediation SLAs, and documented exceptions.
- Restrict install scripts and automated hooks. A dependency install command can execute code; run it inside jobs without secrets and sensitive write permissions.
- Separate private dependency-download credentials from publish credentials. Registry read credentials should only read required namespaces and appear solely during package retrieval steps.
- Monitor sudden shifts in versions, download sources, checksums, and dependency behavior. When a compromise is suspected, block specific versions or sources without needing whole-registry admin rights for the pipeline.

## 6. Protecting Artifacts and Proving Build Provenance

Artifacts carry outputs from build to release and deployment. If a pipeline checks source code yet fails to verify the actual deployed artifact, an attacker can substitute the artifact after testing.

A trustworthy process must:

- Build the artifact once from an identified source revision, locked dependencies, and a controlled build environment. Record commit, workflow, builder, timestamp, dependencies, and key build parameters.
- Compute a digest (e.g., SHA-256) and use the digest to identify the artifact across stages. Filenames or tags can be reused and are insufficient to prove unchanged contents.
- Generate signed provenance or attestations linking the artifact digest to the source revision and builder identity. Signatures hold value only when signing identities and trust policies are enforced.
- Store artifacts in repositories with access controls, immutability, or overwrite protection. Log who creates, downloads, replaces, deletes, and releases artifacts.
- Verify provenance, signatures, digests, repository, branch, workflow, and builder prior to deployment. Verification policies must reject artifacts lacking proper provenance or built by unapproved workflows.
- Promote the exact verified artifact from dev to staging to production. Never rebuild separately for production if rebuilding alters content without corresponding verification.

SBOMs describe an artifact's components and support impact assessment when a dependency vulnerability is disclosed. SBOMs do not replace provenance: an SBOM answers what an artifact contains, whereas provenance answers how and by whom the artifact was produced. Both must bind to the exact digest.

## 7. Separating and Auditing Deployment Steps

Deployment is the step capable of modifying systems serving end users. Therefore, production deployment permissions must be separately granted, conditional, and auditable.

- Use environments or equivalent controls to set protection rules: allowed branches/tags, mandatory reviewers, deployment windows, and approval conditions.
- Use separate identities per environment. Staging deploy cannot deploy to production; deploying one service cannot alter the entire cluster or cloud account.
- Allow only the deploy job to request target-environment access tokens. Issue tokens just before the operation, restrict audience and resource, and let tokens expire or revoke upon job exit.
- Re-verify artifact digest and provenance immediately before deploying. Never rely solely on an earlier build job having succeeded.
- Record approvers, workflow run, commit, artifact digest, deploy identity, target environment, outcome, and timestamps. Logs must support traceability without containing secrets.
- Maintain rollback procedures targeting known, verified artifacts. Rollbacks must also use appropriately scoped identities and be logged.
- For high-risk changes, use canary, progressive delivery, or health gates to limit impact if a release has defects.

Manual approval does not replace technical controls. Approvers must be able to see which changes are being released, which artifact digest will be deployed, and security gate results. If content can be altered after approval, the approval is no longer bound to what actually gets deployed.

## 8. Example: Job-Level Permission Separation in GitHub Actions

The following workflow illustrates separating test, build, and deploy jobs. This is a reference skeleton: replace commit SHA placeholders with full SHAs of reviewed actions, adjust artifact paths, and verify provenance using your organization's tools.

```yaml
name: pipeline

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

# Default permission is read-only for source.
permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/test.sh

  build:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
      attestations: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - run: ./ci/build.sh
      - uses: actions/attest-build-provenance@<FULL_COMMIT_SHA>
        with:
          subject-path: dist/**
      - uses: actions/upload-artifact@<FULL_COMMIT_SHA>
        with:
          name: release-bundle
          path: dist/

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: build
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      actions: read
      id-token: write
    steps:
      - uses: actions/checkout@<FULL_COMMIT_SHA>
      - uses: actions/download-artifact@<FULL_COMMIT_SHA>
        with:
          name: release-bundle
          path: dist/
      - name: Verify artifact provenance and digest
        run: ./ci/verify-provenance.sh dist/
      - name: Deploy with federated identity
        run: ./ci/deploy.sh dist/
```

Key points to note:

- Pull requests only run the `test` job, which reads source and receives no release secrets.
- `build` runs only after pushes to `main`; `id-token` and `attestations` permissions appear solely on the provenance-generating job.
- `deploy` runs only after build, targets the `production` environment, and uses an OIDC-federated identity. Environment protection rules must require approvals and appropriate branch restrictions.
- The deploy job downloads the built artifact and verifies its provenance and digest before deploying. The verification script must enforce actual trust policies, not merely check that an attestation file exists.
- Actions must be pinned to full commit SHAs. Placeholders in the example are not valid values for production use.

This example does not automatically configure cloud trust policies, runners, network egress, secret stores, or branch protection. Those layers must be configured on their respective platforms and audited alongside the workflow.

## 9. Configurations That Increase Blast Radius

The following warning signs commonly indicate permissions broader than necessary:

| Warning Sign | Risk | Remediation |
|---|---|---|
| One admin token used across all jobs | Malware in any job can take over the entire pipeline | Create separate identities, short-lived tokens, and per-job permissions |
| Pull requests can read secrets or use internal runners | Untrusted code gets a path to internal systems | Separate events, runners, and permissions; grant no secrets to untrusted PRs |
| Actions or images use mutable tags | Executed code can change without review | Pin commit SHAs or digests, update via review processes |
| Long-lived runners with shared workspaces | Credentials, processes, or files persist across jobs | Use ephemeral runners, isolate pools, and enforce verifiable cleanup |
| Caches shared between trusted and untrusted jobs | Cache poisoning alters build inputs | Partition caches and verify data before use |
| Artifacts fetched by name without verifying digest | Wrong artifact deployed or artifact substituted | Bind via digests, provenance, and immutable storage |
| Rebuilding in every environment | Released content can differ from tested content | Build once, promote the same verified artifact |
| Deploy uses long-lived, broadly privileged admin credentials | Exposed secret impacts multiple resources | OIDC/workload identity, scoped per environment and resource |
| Approval not bound to a specific artifact | Deployed content can differ from approved content | Display commit and digest, re-verify before deployment |

When remediating a warning sign, inspect both effective permissions and data paths. For example, narrowing tokens while still allowing a job to write a cache consumed by a trusted deploy job preserves an attack path. Similarly, an ephemeral runner can still be abused during its run if it holds broad network access and overly wide secrets.

## 10. Process for Implementing the Principles

Apply changes systematically in the following order:

1. **Map identities and resources.** Inventory workflows, events, jobs, runners, tokens, secrets, registries, artifact stores, and target environments. Record owners and current permissions.
2. **Classify trust levels.** Separate fork code, unprotected branches, protected branches, release tags, and production jobs. Define which data or systems each group may access.
3. **Narrow default permissions.** Disable unnecessary write rights, eliminate shared credentials, and move permissions to the exact jobs and resources that need them. Inspect implicit platform permissions.
4. **Separate runners and credentials.** Isolate untrusted jobs, adopt ephemeral runners where possible, migrate long-lived credentials to workload identities, and restrict trust conditions.
5. **Protect inputs and outputs.** Pin actions/dependencies, govern caches, generate digests and provenance, and store immutable artifacts.
6. **Establish security gates and deploy conditions.** Define which scan results block releases, exception workflows, approvers, and eligible deployment artifacts.
7. **Test attack paths.** Test an untrusted pull request, a job without write rights, an artifact with a wrong digest, and an identity from the wrong branch/environment. Each scenario must be denied at the proper boundary.
8. **Monitor and review periodically.** Reconcile granted permissions against actual usage, audit unexpired tokens, stale runners, unpinned actions, and overdue exceptions.

Start with permissions capable of the largest damage: production access, registry write access, artifact signing rights, and runner administration. Then expand to remaining jobs. Verify every change clearly to avoid accidentally breaking pipeline operations or leaving excess permissions behind.

## 11. Verification and Self-Assessment Questions

A design meets requirements when it can be backed by evidence rather than just configuration claims:

- Can a pull request test job read production secrets or write to a registry? What evidence comes from effective permissions and a test run?
- Are each job's tokens constrained by repository, branch, environment, audience, and lifetime?
- Can a compromised job read another job's workspace, credentials, or cache?
- Are critical actions, images, and dependencies pinned to immutable versions and updated through review?
- Do deployed artifacts carry digests and provenance linked to trusted source revisions, workflows, and builders?
- Does the deploy job re-verify artifacts, require approvals, and use a target-environment-specific identity?
- Do logs record actor, workflow run, commit, digest, approval, and deploy outcome without leaking secrets?
- Do permission exceptions have owners, justifications, scopes, expirations, and review dates?

Effectiveness can be tracked using metrics such as percentage of workflows using minimal default permissions, percentage of actions pinned by SHA, percentage of released artifacts with valid provenance, remaining long-lived credentials, runners shared across trust levels, and token revocation time during incidents. Metrics should tie to improvement targets; never treat the sheer number of security gates or generated alerts as self-evident proof of security.

When a credential or runner compromise is detected, isolate the job/runner, revoke related identities and tokens, block suspected artifacts or versions, and trace across workflow runs, digests, provenance, and deployment logs. After remediation, update trust policies and re-test the bypassed boundary. The goal is to ensure a compromise at a single step never automatically grants control over the entire pipeline and production environment.
