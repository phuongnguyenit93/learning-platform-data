# The Role of the Pipeline in the Software Supply Chain

A CI/CD pipeline is an automated chain of tasks that ingests changes, validates, packages, and delivers software to target environments. CI (Continuous Integration) continuously integrates and verifies changes; CD (Continuous Delivery or Continuous Deployment) manages release preparation and deployment. In the software supply chain, the pipeline is where source code and other inputs are transformed into distributable artifacts. The pipeline is also a critical trust boundary: a change accepted by the pipeline can pass through multiple systems, use authentication credentials, and ultimately run in production.

Therefore, protecting a CI/CD pipeline must cover the entire path from source code and workflow definitions to runners, dependencies, secrets, release artifacts, and deployment steps. A single vulnerability scanner cannot protect this entire path. The goal is to ensure each step holds only necessary privileges, inputs are controlled, outputs have verifiable provenance, and every release decision leaves audit evidence.

## 1. Where Does the Pipeline Sit in the Software Supply Chain?

The software supply chain consists of many collaborating components: source repositories, contributors, pipeline configurations, CI/CD platforms, execution machines (runners), build tools, libraries and base images, secret management systems, artifact stores, registries, deployment environments, and operators. The pipeline connects these components and governs how a change becomes released software.

A common flow can be represented as follows:

~~~mermaid
flowchart LR
    A["Source code and workflow config"] --> B["Trigger and policy checks"]
    B --> C["Runner and build environment"]
    C --> D["Dependency resolution and build"]
    D --> E["Tests and security gates"]
    E --> F["Artifact and SBOM"]
    F --> G["Provenance and signature"]
    G --> H["Registry or release repository"]
    H --> I["Deployment verification and approval"]
    I --> J["Target environment"]
    J --> K["Audit, monitoring, and rollback"]
~~~

Each stage answers a different security question:

| Stage | Role | Control Questions |
|---|---|---|
| Source code and workflows | Define the content to be executed | Who can modify code and pipeline definitions? Have changes been reviewed? |
| Triggers and policies | Decide when and on which events the pipeline runs | Are events from untrusted branches or forks granted excessive privileges? |
| Runners | Execute commands and process build data | Is the runner shared, retaining residual data, or holding administrative privileges? |
| Dependencies and tools | Supply components for building | Can versions, download sources, and integrity be verified? |
| Secrets and identities | Grant access to resources | Which job truly needs access, for how long, and with what scope? |
| Artifacts and registries | Store build outputs | Can exact artifacts be identified and silent replacement prevented? |
| Deployment | Deliver artifacts into target environments | Are the exact artifact, target environment, and proper approvers verified? |
| Audit | Preserve operational evidence | Can a running version be traced back to its corresponding commit and build? |

The pipeline is part of the supply chain, not a tool standing outside it. If a workflow is altered without authorization, a runner is hijacked, a dependency is substituted, or a credential is leaked, build outputs can be compromised even when the application code has no obvious vulnerabilities.

## 2. Identifying Trust Boundaries

A trust boundary is the point where data, executable code, identities, or access rights cross from one control domain to another. When designing a pipeline, identify where untrusted data is processed and where a job can exercise permissions on another system.

Critical boundaries include:

| Boundary | Typical Risks | Required Controls |
|---|---|---|
| Pull requests, forks, and protected branches | Code supplied by external or unapproved users can be executed in CI | Mandatory reviews, branch protection, token permission limits, and no secrets for jobs processing untrusted code |
| Source code and workflows | Workflow edits can inject commands, switch runners, or exfiltrate secrets | Review workflow changes, CODEOWNERS permissions or equivalent, and control modification rights over release configs |
| CI/CD platform and runners | Runners can be hijacked or retain tokens, files, and processes from previous jobs | Ephemeral runners, job isolation, image patching, network restrictions, and tearing down environments after execution |
| Runners and dependencies | Replaced dependencies or actions can execute arbitrary code during build | Pin versions, verify sources and checksums/signatures, use trusted registries |
| Jobs and secrets | Build code can read or exfiltrate credentials | Per-job and per-environment secrets, short-lived credentials, least privilege, log and egress restrictions |
| Builds and registries | Artifacts can be replaced, overwritten, or mislabeled | Digest-based identification, restricted write permissions, immutability where appropriate, artifact signing and verification |
| Pipeline and deployment environments | A build job could hold unintended deployment permissions | Separate deployment jobs, environment protections, approvals, and dedicated deployment identities |

In particular, code in a pull request must be treated as untrusted input until reviewed and accepted. That code can execute build scripts, tests, or package manager hooks. If a job executes that code while holding repository write tokens, cloud credentials, or release secrets, malicious code can abuse the job's privileges. Masking secret values in logs does not stop malicious code from sending secrets over the network or encoding them before printing to logs.

On platforms with events that run workflows using the target repository's permissions, clearly understand the difference between the permissions of the event and the trust level of the checked-out code. For example, in GitHub Actions, the `pull_request_target` event runs with the permission context of the base repository; do not check out and execute untrusted pull request code inside a workflow carrying those permissions. An event name or a passing workflow status does not by itself prove that the executed content is safe.

A data-flow diagram should mark at minimum: the source of each input, execution identities, granted permissions, artifact storage locations, and approval points. This diagram helps expose paths where untrusted code can reach secrets or release resources.

## 3. Applying Least Privilege per Job

Least privilege means every user, token, runner, and job receives only the exact permissions needed to complete its task, for only as long as necessary. Pipelines should scope permissions at the job level or the smallest unit supported by the platform, rather than granting one broad credential to the entire workflow.

A reference permission split:

| Job Type | Appropriate Permissions | Permissions to Avoid |
|---|---|---|
| Pull request verification | Read source code and dependencies; run tests in an isolated environment | Deployment secrets, repository write access, or publish permissions |
| Build | Read source, fetch dependencies, and write outputs to the job's workspace | Runner admin privileges, production deployment permissions |
| Artifact verification | Read artifacts, generate reports or attestations per policy | Modifying source or overwriting released artifacts |
| Publish | Write only to the designated repository or registry | Admin access over the entire registry or cloud account |
| Deploy | Read verified artifacts and access only the target environment | Arbitrary rebuild permissions or access to all environments |

Practical principles:

- Set default permissions to none or read-only; explicitly declare write permissions only on the jobs that actually need them.
- Use separate identities for verification, publishing, and deploying. Never reuse a broad token across all stages.
- Prefer federated workload identities and OIDC to exchange job identities for short-lived credentials. Constrain credential issuance conditions by repository, branch, workflow, audience, and environment.
- If long-lived secrets must be used, store them in a secret manager, restrict which users and jobs can access them, rotate periodically, and log usage.
- Do not place secrets in build variables that can be written to artifacts, caches, logs, or metadata.
- Do not grant production secrets to jobs processing pull requests from forks or untrusted sources.
- Restrict runner outbound network access to reduce data exfiltration and fetching scripts from arbitrary sources.
- Separate approval permissions from execution permissions when the release process requires two-person control or independent sign-off.

Short-lived credentials reduce the window during which an exposed credential can be abused, but they do not solve overly broad permissions on their own. A token lasting only a few minutes is still dangerous if during those minutes it holds administrative privileges or can publish arbitrary code.

## 4. Protecting Runners and Execution Environments

The runner is where commands from the repository, dependencies, and build tools actually execute. Thus, the runner is part of the attack surface. An attacker who compromises a runner can read workspace data, steal active tokens, alter outputs, or affect other jobs if the environment is shared insecurely.

Essential measures:

1. **Prefer ephemeral runners.** Provision a clean environment per job, then destroy or rebuild it upon completion. Do not let workspaces, credentials, background processes, or temporary files persist for the next job.
2. **Isolate jobs of different trust levels.** Fork jobs, normal build jobs, and release jobs should not share a machine holding sensitive permissions or data.
3. **Reduce build process privileges.** Avoid running entire jobs with administrative rights; restrict access to the Docker socket, host filesystem, devices, and host namespaces.
4. **Manage runner images as software components.** Use images with clear provenance, apply patches, remove unnecessary tools, and control how images are modified.
5. **Restrict network connectivity.** Allow access only to required registries, services, and endpoints. Monitor anomalous connections and avoid having jobs download and execute arbitrary scripts from the Internet.
6. **Protect caches and workspaces.** Do not share writable caches across different trust domains without partitioning and verification mechanisms. Do not treat caches as trusted data simply because they were created inside CI.
7. **Log and update runners.** Track runner versions, configurations, access events, and patch status; revoke runners showing signs of compromise.

Self-managed runners must have an owner, an update process, and a revocation plan. If an organization cannot guarantee isolation, patching, and auditing of runners, it should consider managed runner services with appropriate security properties.

## 5. Controlling Dependencies and Build Tools

Pipelines routinely fetch libraries, container images, actions, plugins, and tools from multiple sources. Every downloaded component can execute code or affect the artifact. Risks come not only from known vulnerabilities, but also from hijacked dependencies, spoofed packages, substituted versions, or untrusted distribution sources.

Controls should be combined together:

- Declare direct and transitive dependencies in manifests and commit lockfiles so builds resolve the same set of versions.
- Prefer immutable versions or digests for container images and actions; avoid referencing moving branches or mutable tags.
- When supported by the platform, pin actions or reusable workflows by a reviewed full commit hash.
- Verify checksums, signatures, or provenance metadata when provided by the ecosystem; do not treat HTTPS alone as proof that a package comes from the rightful publisher.
- Use controlled internal registries or proxies to manage sources, cache, inspect, and block/quarantine dependencies.
- Scan dependencies for vulnerabilities periodically and upon changes; assess exploitability, usage scope, and component exposure.
- Track build tools, compilers, plugins, and base images just like dependencies. They can affect outputs even when application dependencies do not change.
- Restrict install scripts and automated hooks when unnecessary; execute them inside isolated runners with low privileges.

Lockfiles pin resolved versions, but do not prove a package is safe or from the genuine publisher. Pinning commit hashes fixes the referenced action content, but still requires vetting providers and intentionally updating when fixes are released. Dependency control is a process of managing origin, integrity, and risk—not merely selecting a scanning tool.

## 6. Proving Build Provenance

Provenance (build origin evidence) describes how an artifact was produced: from which source code, by which builder, under which workflow, and with which inputs. This evidence helps consumers verify whether an artifact genuinely came from an organization-authorized process.

Useful provenance typically links:

- **Artifact:** output name and digest. A digest is a content identifier that accurately distinguishes two artifacts even if they share the same name or tag.
- **Source:** repository, specific commit, and ref or branch that triggered the build.
- **Builder:** identity of the platform or workload that performed the build.
- **Process:** workflow, workflow definition version, run ID, and significant parameters.
- **Inputs:** dependencies, base images, and components that materially affect the output.
- **Time and context:** build timestamp, trigger event, and details required to evaluate against policy.

Three types of evidence commonly used together should be distinguished:

| Component | Question Answered | Limitation |
|---|---|---|
| SBOM (Software Bill of Materials) | Which software components are inside the artifact? | Does not itself prove which commit or workflow built the artifact |
| Provenance | From which source and process was the artifact created? | Does not itself prove all inputs are safe or the code has no vulnerabilities |
| Digital Signature | Which identity signed this digest or attestation, and has the content been altered? | A valid signature does not mean the signer or signing process is trusted by policy |

The release process should generate an SBOM and provenance bound to the artifact's digest. Signatures can be created using keys protected in KMS/HSM or keyless/short-lived signing based on workload identity, depending on the platform. Signing identities must be restricted so only authorized release jobs can sign the corresponding artifact types.

At deployment time, the verification system must check at least:

1. The signature or attestation is valid and bound to the exact digest of the artifact being deployed.
2. The builder and workflow identities are on the trusted list.
3. The repository, commit, and ref comply with policy—for instance, the commit was reviewed and originated from a protected branch.
4. The artifact was produced by an authorized build run with all mandatory checks completed.
5. The SBOM and dependency assessment results meet the organization's risk thresholds.

Generating attestations without verifying them at consumption time creates no effective control. Likewise, checking a signature while ignoring the signer identity, source, and digest can accept an artifact signed by an untrusted workload. Policy must define who is allowed to build, who is allowed to sign, and which artifacts are allowed to be deployed.

A critical principle is **build once, promote the same artifact across environments**. Once an artifact is verified and signed, staging and production should receive that exact digest. If rebuilt separately for production, the new output may differ from the verified output; previous build evidence then no longer attests to the running artifact. When environment-specific configuration is needed, supply it through controlled deployment mechanisms and record it in the audit trail.

Provenance also differs from reproducible builds. Reproducible builds aim to allow independent parties using identical inputs to produce bit-for-bit identical outputs. Provenance records the source and process that produced a specific output. The two techniques complement each other but do not replace one another.

## 7. Placing Security Gates in the Right Positions

A security gate is a policy condition that must be met before the pipeline advances to the next step. Effective gates combine automated checks with clear exception handling rules. If gates are placed too late, unsafe artifacts may already be published or deployed. If gates produce too many irrelevant alerts, development teams may lose trust and look for ways to bypass them.

Gates can be organized across the lifecycle:

| Timing | Suggested Checks | Gate Pass Conditions |
|---|---|---|
| Pull request | Reviews, tests, SAST, secret scanning, IaC and workflow config checks | No critical policy violations; required checks completed |
| Before or during build | SCA, dependency verification, base image and build tool checks | Inputs comply with source and version policies |
| After build | Artifact testing, container/package scanning, SBOM and provenance generation | Artifact identified by digest; check results linked to the exact digest |
| Before publish | Signature, publish permission, metadata, and release policy checks | Only qualifying artifacts are written to the release registry |
| Before deploy | Provenance, signature, digest, approval, and environment policy verification | Both artifact and deployment are authorized |
| After deploy | Smoke tests, health checks, monitoring, and change verification | Results recorded; rollback triggered if operational conditions fail |

Not every alert needs to block the pipeline. Organizations should define thresholds based on severity, exploitability, reachability of the affected component, service exposure, and remediation availability. For example, a critical vulnerability with active exploitation in a component used by the application may block a release; a low-risk warning in an unloaded component may be tracked and resolved within another SLA.

Exceptions require an owner, justification, scope, mitigating controls, and an expiration date. Do not create a generic bypass button that can be used indefinitely. Every gate bypass must be recorded in audit logs and remain queryable. Mandatory checks should be enforced via branch or environment protection policies so workflow edits cannot silently remove them.

Tools such as SAST, SCA, secret scanning, IaC scanning, container scanning, and license checks provide different signals. No single tool covers all risks. Results must be bound to the corresponding commit or digest to avoid reusing a report from one version for another artifact.

## 8. Controlling Release and Deployment Steps

Deployment is when an artifact leaves the build environment and is granted permission to run in the target environment. Deployment privileges typically carry greater impact than code testing privileges, so they must be separated and protected.

A controlled deployment process should:

- Accept artifacts only from approved registries or release repositories.
- Verify the digest, signature, and provenance immediately before deployment; do not rely solely on mutable tags like `latest`.
- Use separate identities per environment. A staging deployment job should not automatically have production deployment permissions.
- Use short-lived credentials and grant them to the job only after approval conditions are met.
- Protect the production environment with approvals, policies, and restricted approver lists.
- Record deployment configuration versions, parameters, manifests, target clusters or resources, and execution outcomes.
- Use tested rollout strategies, health checks, and rollback procedures; rollbacks must point to an artifact with a known, verified digest.

The audit trail of a deployment should answer: who or which workload initiated it; who approved it; which commit and workflow run built the artifact; which digest was deployed; which provenance and signature were verified; which environment it was deployed to; which configuration was applied; and what the outcome and any remediation actions were. Logs must be protected from modification or deletion by the deployment identity itself, and retained long enough for investigation and audit requirements.

If a break-glass mechanism is needed for emergency incidents, it must have a narrow scope, short duration, designated owner, and separate audit logging. Emergencies must not eliminate the ability to determine which artifact ran and who authorized it.

## 9. Controlled Reference Pipeline Flow

A general flow can be implemented in the following sequence:

1. **Ingest change:** verify contributor identity, review status, target branch, and repository protection policies. Code from forks is processed in jobs without secrets and with only necessary read access.
2. **Prepare environment:** provision an ephemeral runner, managed image, and minimal access rights. Separate runners by job trust level.
3. **Verify inputs:** check out a specific commit, use lockfiles, verify dependency sources and tool versions. Record inputs that affect the build.
4. **Test and build:** run tests, SAST, SCA, secret scanning, and relevant configuration checks. Build only from the identified commit.
5. **Evaluate outputs:** scan artifacts, generate an SBOM, compute the digest, and evaluate release gates.
6. **Generate evidence:** generate provenance linking the digest to source, builder, workflow, and inputs; sign the artifact or attestation with an authorized identity.
7. **Publish:** use a job with restricted write access to push the artifact to the registry. Never grant pull request check jobs write access to the release registry.
8. **Deploy:** re-verify digest, signature, provenance, and environment policies; require approval if needed; use a dedicated deployment identity.
9. **Record and monitor:** store audit records, verify service health, monitor anomalies, and maintain a rollback path to a verified artifact.

For example, a pull request adds a new dependency. The check job runs on an ephemeral runner, without release secrets and with read-only repository access. The pipeline checks the lockfile, package source, SCA results, and tests. After the pull request is reviewed and merged, the release pipeline builds from the protected commit, generates an SBOM and provenance, and signs the artifact by digest. The deploy job verifies that the requested digest matches the digest in provenance, that the builder and workflow are allowed, that gates passed, and that an authorized person approved. Once deployment completes, audit records link the commit, build run, artifact, and production environment. If an issue is discovered, operations can identify the exact artifact to roll back.

## 10. Measuring Pipeline Protection Effectiveness

Pipeline protection must be measured and reviewed as repositories, runners, dependencies, or CI/CD platforms change. Useful metrics to track include:

- Percentage of workflows using restricted default permissions and explicit job-level permission declarations.
- Percentage of jobs processing untrusted code that receive no secrets or publish/deploy permissions.
- Percentage of runners that are ephemeral, patched, and standardized.
- Percentage of released artifacts with valid SBOMs, provenance, and signatures.
- Percentage of deployments verifying digests and provenance prior to execution.
- Number of open security gate exceptions, their age, and number of overdue exceptions.
- Time from detecting a risky dependency or runner to remediation.
- Percentage of publish and deploy events with complete audit data for traceability.

Metrics must reflect control quality, not just scan counts. For example, a high percentage of signed artifacts means little if the deployment system does not verify signatures or accepts any signing identity. Similarly, ephemeral runners are insufficient if every job still receives administrative credentials.

When reviewing a pipeline, trace an actual artifact from commit to running environment. Determine who can edit workflows, which jobs execute untrusted code, which runners run that code, where dependencies come from, which credentials are present, which digest is published, where provenance is verified, and whether audit records prove the deployment decision. Tracing a concrete path typically exposes permission and evidence gaps far better than simply checking a list of tools.

## 11. Common Mistakes

- **Protecting only source code:** the repository has solid reviews, yet workflows, runners, or dependencies can still be altered or hijacked.
- **Sharing a single token across all jobs:** a vulnerability in a test step can turn into publish or deploy privileges.
- **Granting secrets to untrusted pull requests:** build scripts or dependencies can read and exfiltrate credentials.
- **Using long-lived runners across multiple trust domains:** leftover data and privileges can be exploited by subsequent jobs.
- **Relying solely on tags to identify artifacts:** tags can be moved; verify the digest of the actual content.
- **Signing without verifying:** signatures provide no protection if the deployment step does not check signer identity, attestations, and policy.
- **Rebuilding in production:** the running artifact may differ from the artifact that was tested and approved.
- **Allowing indefinite gate bypasses:** exceptions without owners and expiration dates become the default release path.
- **Storing logs in the same privilege domain that can modify them:** someone with deploy access can erase tracks if audit records are not independently protected.

## 12. Reference Frameworks

The following frameworks and formats can be used to design, assess, or standardize controls:

- **NIST Secure Software Development Framework (SSDF), SP 800-218:** secure software development practices across the entire lifecycle.
- **SLSA (Supply-chain Levels for Software Artifacts):** a model for strengthening assurances over build processes and provenance.
- **in-toto:** a model for describing and verifying steps in the software supply chain.
- **Sigstore:** an ecosystem supporting signing and verification of artifacts, container images, and attestations.
- **SPDX and CycloneDX:** common formats for representing SBOMs.
- **OWASP CI/CD Security Cheat Sheet:** risks and practical measures for securing CI/CD pipelines.

These frameworks provide a shared vocabulary and control model for organizations to adopt. Select requirements that match system architecture, risk level, and operational capability, then verify them against actual configurations and evidence from build, publish, and deploy runs.
