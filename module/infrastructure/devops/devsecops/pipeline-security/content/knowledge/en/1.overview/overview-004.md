# Assets to Protect: Source Code, Secrets, Runners, and Artifacts

In the **DEVSECOPS_PIPELINE_SECURITY** module, protecting a CI/CD pipeline starts with accurately identifying assets and understanding how they connect. A pipeline may scan source code thoroughly yet still be compromised if workflows hold overly broad privileges, shared runners retain malicious code, dependencies are substituted, or release artifacts lack origin verification.

A CI/CD pipeline is a processing chain with permissions to read, transform, and deliver code. At each step, the system can access repositories, tokens, signing keys, registries, deployment environments, and internal data. Therefore, the protection scope must encompass inputs, workflow definitions, execution environments, machine identities, outputs, and audit evidence.

## Learning Objectives

After this lesson, learners will be able to:

- Inventory critical assets in a CI/CD pipeline and assess the impact when each asset is exposed, altered, or unavailable.
- Identify trust boundaries across unreviewed code, orchestrators, runners, dependency sources, artifact stores, and deployment environments.
- Select appropriate protections for source code, workflows, runners, dependencies, secrets, and artifacts.
- Explain why least privilege, immutable artifacts, provenance verification, and deployment logs must be enforced end to end across the pipeline.

## 1. Viewing the Pipeline as a Chain of Linked Assets

An asset is any data, identity, component, or environment that has value to building and releasing software. Beyond source code and binaries, assets include workflows, runners, caches, tokens, deployment configurations, signatures, SBOMs, and logs. Intermediate assets also need protection: a poisoned cache or a stolen temporary token can corrupt the entire final outcome.

When classifying assets, consider four properties:

| Property | Question to Answer | Example Impact if Compromised |
|---|---|---|
| Confidentiality | Who is allowed to read the asset? | Deployment tokens or private source code is exposed. |
| Integrity | Who is allowed to modify it and how are unauthorized changes detected? | A workflow is altered to skip checks or a binary is replaced. |
| Availability | Is the asset available when the pipeline needs it? | Registries, runners, or signing systems are disrupted, halting releases. |
| Authenticity / Provenance | Can we prove who created the output, from which source, and by which process? | An artifact cannot be reliably tied to an approved commit, workflow, and builder. |

In CI/CD, integrity and provenance directly determine the trustworthiness of a release. However, confidentiality cannot be overlooked: an attacker can use an exposed secret to bypass integrity controls at the deployment stage.

### Typical Asset Inventory

| Asset Group | Components to Inventory | Primary Risks if Compromised |
|---|---|---|
| Source code and references | Repositories, branches, commits, tags, pull requests, repository settings | Malicious code injection, history rewriting, or releasing from an unapproved reference. |
| Pipeline definitions | Workflow files, build/test/deploy scripts, shared templates, parameters, and run conditions | Unauthorized command execution, bypassing security gates, or data exfiltration. |
| Runners | Virtual machines, containers, OS images, workspaces, build tools, runner identities | Malware persisting between jobs, token theft, or tampering with build outputs. |
| Dependencies and toolchains | Direct/transitive libraries, actions/plugins, base images, compilers, package registries | Spoofed dependencies, malware during installation, or non-reproducible builds. |
| Secrets and identities | SCM tokens, deploy keys, cloud credentials, signing keys, service accounts, OIDC permissions | Unauthorized access to repositories, registries, cloud, or production environments. |
| Artifacts and build evidence | Binaries, packages, container images, digests, signatures, SBOMs, provenance, release manifests | Output replacement, releasing artifacts of unknown origin, or inability to investigate. |
| Deployment environments | Target infrastructure, manifests, IaC, environment configs, approval rights, and deploy identities | Wrong-environment deployment, unauthorized config changes, or privilege escalation. |
| Operational data | Logs, check reports, caches, temporary workspaces, approval history | Data leaks, poisoning job outputs, or loss of audit evidence. |

The inventory above is a starting point. Each organization should add system names, owners, storage locations, data classifications, access permissions, and retention periods for each real asset.

## 2. Source Code and Pipeline Definitions

Source code is the input that directly shapes released software. Branches, commits, tags, and pull requests determine which version gets verified and built. If an attacker alters code or modifies a release reference, downstream checks may still pass while producing compromised output.

Typically required protections include:

- Protect release and main branches with mandatory reviews, required automated checks, and restrictions on push or force-push rights.
- Use CODEOWNERS or equivalent mechanisms to require responsible owners to review changes to sensitive paths, especially workflows, release scripts, security configs, and IaC.
- Control creation, modification, and deletion of release tags. When higher assurance is needed, use signed commits or tags and verify signatures before releasing.
- Enable secret scanning and code checks proportional to project risk. When a committed credential is detected, revoke or rotate the credential; removing the string from Git history does not invalidate the old credential.
- Bind check results to specific commits. Do not rely solely on branch names like `main` or labels like `latest`, because their contents change over time.

Pipeline definitions are also privileged code. A workflow change can dictate which commands run, which data enters the environment, which secrets are accessed, and which artifacts are published. Consequently, review workflows just like application code; restrict who can edit shared workflows; version-control templates; and log policy changes.

In particular, never allow untrusted code from external pull requests to run in a context holding secrets or write tokens. For workflow trigger events with elevated permissions, thoroughly check event sources, input parameters, and how the workflow checks out or executes code. Never interpolate user-controlled data directly into shell commands; pass data through validated environment variables and handle it safely.

A least-privilege configuration can start by granting read repository access at the job scope, then adding only the permissions required by the specific job that needs them. The example below uses GitHub Actions permission syntax; other platforms should apply equivalent controls:

```yaml
permissions:
  contents: read

jobs:
  verify:
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<FULL_COMMIT_SHA>
```

`<FULL_COMMIT_SHA>` is a placeholder to be replaced by a reviewed full commit SHA. Pinning actions by SHA prevents a tag from being moved to different content; pinning still requires an update and version review process to receive security patches.

## 3. Runners and Execution Environments

The runner is where build, test, scan, and deploy commands actually execute. Runners typically have permission to read source, download dependencies, access caches, and receive tokens from the orchestrator. Therefore, a runner must be treated as a privileged identity and an independent security boundary.

If a runner is compromised, malicious code can read the workspace, capture environment variables, alter outputs, tamper with subsequent steps, or persist to attack later jobs. Risk rises sharply when multiple repositories or trust levels share a machine with persistent workspaces, credentials, or caches.

Key control principles:

1. **Isolate by trust level.** Never run pull requests from untrusted sources on runners with production permissions or shared with release jobs. Separate runners by organization, repository, environment, and workload type as needed.
2. **Prefer ephemeral runners.** Provision a fresh runner or execution environment per job, then destroy or verifiably clean it. If long-lived runners must be used, enforce image rebuilds, patching, configuration checks, and state wiping between jobs.
3. **Reduce process privileges.** Run under unprivileged accounts; avoid granting administrative privileges, Docker socket access, or host modification capabilities unless required by the job.
4. **Control network and sensitive data.** Restrict outbound connections as needed; protect metadata services; prevent runners from accessing broader internal networks than necessary.
5. **Manage images and tools.** Use maintained base images with explicit versions and regular updates. Inventory compilers, SDKs, plugins, and security tools included in the image.
6. **Do not treat runner labels as security boundaries.** Labels only route jobs. Actual permissions must be enforced through isolation, identity, network policy, and resource access controls.

Self-hosted runners require particularly thorough assessment because they often sit close to internal networks or deployment systems. Route only workloads of appropriate trust to those runners; an unreviewed pull request should never get a chance to execute code on a machine with network paths to production.

## 4. Dependencies, Actions, and Toolchains

Dependencies include application libraries, transitive libraries, CI platform actions/plugins, container images, base images, compilers, install scripts, and build tools. Every component downloaded or executed expands the software supply chain.

Common attacks include dependency confusion, spoofed packages, hijacked publisher accounts, typosquatting, substituted versions, malicious install scripts, and vulnerable transitive dependencies. A dependency can alter behavior during installation or trigger malicious payloads only inside the build environment.

To control dependency sources:

- Maintain lockfiles and pin specific versions; use checksums or integrity verification features supported by the package ecosystem.
- Configure trusted registries, namespace rules, and source priority orders to mitigate dependency confusion.
- Pin actions, plugins, and images to appropriate immutable identifiers such as commit SHAs or digests. Do not treat mutable tags as proof of unchanged content.
- Scan for vulnerabilities and licenses per project policy; evaluate transitive dependencies, actual exploitability, and upgradability.
- Generate an SBOM to record the components inside an artifact. The SBOM must be bound to the exact artifact digest so recipients know which build it describes.
- Inspect install scripts and executable code from dependencies. Avoid downloading scripts from uncontrolled URLs and executing them directly; if downloading is needed, verify source and integrity before running.

Vulnerability scanning does not prove dependencies are completely safe. It provides only a point-in-time slice of evidence. Download source integrity, publisher identity, versions, review processes, and provenance still must be controlled.

## 5. Secrets, Tokens, and Machine Identities

Secrets are credentials that enable a process or user to perform protected actions. Examples include access tokens, deploy keys, service passwords, cloud credentials, signing keys, and webhook secrets. Machine identities and the permissions assigned to them are also assets: a short-lived token with broad administrative privileges still poses high risk.

Apply the following principles:

- Store secrets in a secret manager or CI platform-integrated secret vault. Never commit secrets into repositories, Dockerfiles, images, configuration files, logs, or artifacts.
- Scope permissions per job and per environment. Code-checking jobs typically need only read access; deploy jobs need deployment permissions; signing jobs need only access to use signing keys.
- Prefer federated identities and short-lived credentials, such as OIDC to obtain permissions from cloud providers. Constrain issuer, audience, repository, branch, workflow, and environment according to the provider's policies.
- Never grant production secrets to jobs processing code from forks or untrusted pull requests. If a job requires secrets, explicitly define who can trigger the job and what code is permitted to run inside it.
- Limit token lifetimes, resource scopes, and permissions. Revoke or rotate credentials when exposure is suspected; inspect access logs for anomalous behavior.
- Do not rely solely on log masking features. Masking can fail under transformations, encodings, or alternative printing methods; avoid printing secrets to stdout, command lines, debug traces, caches, and temporary files.

For example, a build job should not receive credentials capable of writing to a release registry if it only needs to compile and run tests. A publish job can be given a short-lived write token scoped to the exact repository or package. A production deploy job can receive an OIDC identity only when running from a protected workflow, branch, and environment.

## 6. Artifacts, Signatures, and Provenance

Artifacts are outputs generated or passed along the pipeline, such as binaries, packages, container images, packaged config files, SBOMs, signatures, and release manifests. Artifacts are what ultimately reach users or production environments; thus, their integrity and origin must be proven.

A trustworthy artifact must answer these questions:

- What is the artifact's digest? Is the digest computed and stored with the artifact?
- From which repository, commit, and workflow version was it produced?
- Which builder or runner performed the build, using which toolchain and dependencies?
- Which checks ran, and did results satisfy release policy?
- Does the artifact have a valid signature or attestation, and is the signing identity authorized to sign for that source?
- Was the artifact altered between building, storing, promoting, and deploying?

Protective measures should include:

1. Store artifacts in registries or repositories with read/write access controls, auditing, and clear retention policies.
2. Use immutable digests to reference artifacts across stages. Tag names like `stable` or `latest` are helpful for humans, but insufficient to identify exact content.
3. Generate signatures and provenance/attestations for artifacts. Evidence should link the digest to source commit, workflow, builder, dependencies, and check results.
4. Verify signatures, issuer identity, and provenance conditions before promoting or deploying. Simply checking that "a signature exists" is insufficient; verify who signed, for which digest, and whether that identity is authorized by policy.
5. Promote the same verified artifact across environments. Avoid rebuilding independently for production because outputs may differ from tested builds.
6. Store SBOMs and check reports bound to the corresponding digest; when a new dependency vulnerability appears, affected artifacts can be identified.

Provenance is evidence of how an artifact was created. It supports supply chain verification, yet evidence quality depends on the trustworthiness of the builder, signing system, and verification policy. If a runner or signing key is compromised, an attestation can reflect a compromised process; therefore, the evidence-generation source must also be protected.

## 7. Caches, Logs, and Deployment Configurations

Caches speed up pipelines but can become poisoning channels. If an untrusted job can write to a cache that a trusted release job reads, attacker-controlled data can affect build outputs. Separate namespaces or cache keys by repository, branch, and trust level; restrict write permissions; never store secrets in caches; and never treat caches as a source of truth for verified dependencies or artifacts.

Logs and test reports can contain usernames, internal paths, input payloads, or accidentally printed credentials. Restrict readers, enforce retention periods, strip secrets before logging, and protect logs from modification or deletion by the very job being audited. Do not enable broad debug tracing in environments holding credentials without corresponding controls.

Deployment configurations are also critical assets: manifests, Helm charts, Terraform, policies, environment variables, and per-environment settings decide where software runs and with what privileges. Protect them via reviews, change controls, policy checks, and per-environment authorization. Never make production deployment permissions available by default across all jobs.

## 8. Trust Boundaries in the CI/CD Chain

A trust boundary appears whenever data or permissions move from one control domain to another. Being in the same workflow does not mean two steps share the same trust level. For example, code from an external pull request and code on a release branch must be handled as distinct domains.

```mermaid
flowchart LR
    PR["Pull request / unapproved code"] -->|Review and policy| SCM["Protected repository and workflow"]
    SCM -->|Scoped job token| CI["CI orchestrator"]
    CI -->|Isolated job| RUN["Runner / workspace"]
    DEP["Dependency and toolchain registry"] -->|Pin and verify| RUN
    RUN -->|Digest-addressed artifact| REG["Artifact registry"]
    REG -->|Signature and provenance check| GATE["Release security gate"]
    GATE -->|Approval and deploy identity| PROD["Deployment environment"]
    RUN -.->|Logs, SBOM, attestation| AUDIT["Audit evidence store"]
    GATE -.->|Gate results| AUDIT
    PROD -.->|Deployment results| AUDIT
```

At every arrow, determine which data is transferred, which identity performs the action, which permissions are granted, which conditions must be met, and which evidence is recorded. Practical questions include:

- When a pull request is opened, which workflow runs and can that runner access secrets or internal networks?
- Who has permission to modify workflows, runner images, shared actions, and release policies?
- From which registry are dependencies fetched, and are versions locked and integrity verified?
- By which digest is an artifact identified, and who can overwrite or delete it?
- Before deploying, which properties of signatures and provenance does the system verify?
- Who approves production and can that approval be linked to the specific commit, artifact digest, and deployment run?

Boundaries must be designed around the capabilities of the less trusted side. Never assume that repository code is always safe, runners are always clean, dependencies are always genuine, or artifacts remain unchanged after build.

## 9. Common Compromise Scenarios and Mitigations

| Scenario | Threatened Assets | Core Controls |
|---|---|---|
| Malicious pull request runs commands to read tokens | Secrets, runners, repository | Isolate fork jobs, read-only tokens, never grant secrets to unapproved code. |
| Workflow edited to skip scans or exfiltrate data | Pipeline definition, secrets, artifacts | CODEOWNERS workflow review, least privilege, change control, and auditing. |
| Dependency or action substituted | Dependencies, toolchain, artifacts | Pin immutable identifiers, verify checksums/signatures, vet sources, and update via review. |
| Runner hijacked to attack subsequent jobs | Runners, secrets, artifacts | Ephemeral runners, workspace isolation, token revocation, and image rebuilds. |
| Cache from untrusted job used by release job | Caches, dependencies, artifacts | Partition caches by trust level, restrict write rights, and verify inputs. |
| Artifact swapped after checks | Artifacts, production environment | Reference by digest, audited registries, signatures/provenance, and pre-deploy verification. |
| Deployment credential used outside valid workflows | Identities, deployment environments | Short-lived OIDC, subject/audience constraints, per-environment permissions, and approvals. |

Controls must work together. For example, pinning dependencies stabilizes inputs, but provides no protection if a runner is compromised and alters the binary post-build. Artifact signatures detect tampering, yet remain meaningful only when signing keys and signing identities are protected. Evaluate the entire chain instead of viewing any single tool as a complete solution.

## 10. Embedding Assets into Security Gates and Release Audits

An asset inventory only has value when translated into enforceable control conditions. Gates can be structured across the following stages:

| Stage | Checks and Decisions | Evidence to Store |
|---|---|---|
| Before merge | Mandatory reviews, workflow change authorization checks, secret scanning, SAST, and source policy | Commit/PR, reviewers, check statuses, approved exceptions. |
| Before and during build | Verify dependencies, lockfiles, pinned actions/images; proper runner pool and config; scoped job permissions | Workflow version, runner identity/image, dependency list, and scan results. |
| After build | Generate digest, SBOM, signature, and provenance; evaluate tests and vulnerabilities against policy thresholds | Artifact digest, SBOM, attestation, signature, check reports. |
| Before deploy | Verify digest, signature, signing identity, provenance, release policy, and environment approval | Verification results, approvers, deploy identity, and deployment target. |
| After deploy | Record status, actual version, configuration changes, and rollback capability | Timestamp, actor, environment, deployed digest, outcome, and incident links if any. |

Security gates need clear outcomes: pass, fail, or exempted under a process with an accountable owner. For core protections like signature, digest, and release identity verification, default to denying deployment when verification fails. Exceptions require scope, justification, approver, and expiration; never turn temporary alerts into permanent bypasses.

A sufficiently useful audit record typically correlates the following data:

- Source repository, ref, and commit.
- Executed workflow or template version, plus triggering user or event identity.
- Runner identity, execution image, and job permission scope.
- Key dependencies/toolchain or reference to the SBOM.
- Artifact digest, signature, provenance, and verification outcome.
- Security gate results, exceptions, approvers, and target environment.
- Deployment timestamp, executing identity, actual version, and final result.

Logs must be stored with restricted access and appropriate tamper-resistance. Pipeline operators should not have permission to silently erase evidence of their own actions. Periodically verify that audit data is actually generated, queryable, and correlatable from commit to artifact to deployment.

## 11. Asset Inventory and Protection Checklist

When assessing an existing pipeline, walk through the following checklist and record results along with an owner for each item:

- [ ] Repositories, release branches/tags, workflows, scripts, and shared templates are inventoried.
- [ ] Source code and sensitive workflow changes require reviews, mandatory checks, and restricted edit rights.
- [ ] Jobs from untrusted sources are isolated and receive no secrets or excessive write permissions.
- [ ] Runners are segmented by trust level; workspaces, tokens, and job state are cleaned or destroyed after runs.
- [ ] Dependencies, actions, images, and toolchains have clear origins, pinned versions, and verified integrity.
- [ ] Secrets are centrally stored, scoped per job/environment, favor short-lived credentials, and have a revocation process.
- [ ] Artifacts are stored under access control, identified by digest, and bound to appropriate SBOMs, signatures, or provenance.
- [ ] The pipeline verifies artifacts and provenance before promoting or deploying; production has dedicated permissions and approvals.
- [ ] Caches, logs, reports, and temporary data do not expose secrets or let lower-trust jobs poison release jobs.
- [ ] Evidence from source to deployment is traceable, protected, and periodically audited.

If an item is unmet, record the affected asset, potential attack path, owner, mitigation measures, and remediation deadline. Prioritize paths that can turn untrusted code into production access, expose high-privilege credentials, or replace approved artifacts.

## Conclusion

Protecting a CI/CD pipeline requires managing source code, workflows, runners, dependencies, secrets, artifacts, deployment environments, and operational evidence together. For each asset, define the owner, trust boundaries, access permissions, integrity verification method, and audit evidence. When these controls are connected from commit to artifact digest and deployment run, an organization can explain where software came from, under what conditions it was built, and why it was authorized for release.
