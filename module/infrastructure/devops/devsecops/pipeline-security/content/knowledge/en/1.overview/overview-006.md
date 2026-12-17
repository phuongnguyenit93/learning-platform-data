# From Source Code Changes to Permissions Affecting Production Environments

## Why Pipeline Security Is Securing the Authority to Change Systems

A CI/CD pipeline is often viewed simply as an automated sequence of steps: fetch source code, run tests, package, and deploy. That view misses an important property: each step executes under an identity, reads certain data, and holds a specific set of permissions. When a pipeline can release software or alter production infrastructure, whoever controls the pipeline can indirectly control the running system.

`DEVSECOPS_PIPELINE_SECURITY` focuses on protecting that entire chain of authority. Its scope spans source code and workflow definitions, trigger events, runners, dependencies, secrets, artifacts, security gates, and deployment operations. The goal is to ensure a change can reach production only when its origin is controlled, the build runs in an appropriate environment, the artifact is verified, and the deployment identity holds only the exact permissions needed.

A pipeline can be seen as a chain of trust transfer. A reviewed commit does not automatically make a workflow safe; a safe workflow does not make runners or dependencies trustworthy; a signed artifact is not enough if the deployment system fails to check signatures and provenance. Each boundary needs its own control conditions, and evidence from one step must be verified by the next step.

After this lesson, readers will be able to:

- Describe the path from a source code change to an action in production and identify trust boundaries along that path.
- Distinguish permissions of code contributors, workflows, runners, registry accounts, and deployment identities.
- Design least privilege, isolated runners, and short-lived credential issuance.
- Explain the role of SBOMs, signatures, build provenance, and pre-release artifact verification.
- Build security gates with clear policies and retained audit evidence.

## 1. Tracing the Path of Permissions from Commit to Production

A typical release flow can be described as follows:

```mermaid
flowchart LR
    A[Source code change] --> B[Review and branch policy]
    B --> C[Controlled workflow]
    C --> D[Isolated runner]
    D --> E[Minimal dependencies and credentials]
    E --> F[Build artifact]
    F --> G[SBOM, provenance, and signature]
    G --> H[Security gate and artifact verification]
    H --> I[Approval and deployment identity]
    I --> J[Production environment]
```

At each step, ask four questions:

1. **Who or which component can initiate this step?** For example: a contributor opening a pull request, a maintainer merging code, a scheduled cron trigger, or an operator manually dispatching a run.
2. **Which data does this step trust?** For example: pull request content, workflow inputs, packages downloaded from a registry, caches, artifacts, or environment metadata.
3. **Which permissions does this step hold?** For example: reading a repository, writing packages, creating releases, reading secrets, obtaining an OIDC token, or modifying deployments.
4. **How does the next step verify the output?** For example: checking the commit SHA, artifact digest, signature, provenance, scan results, and environment approvals.

If a step accepts untrusted input while running with production permissions, the security boundary is misplaced. If a build runner can self-grant deployment permissions, compromising the runner can turn into an unauthorized deployment. If deployment re-fetches dependencies or rebuilds code instead of using the verified artifact, evidence from the earlier build no longer describes what is actually being released.

Therefore, separate **artifact creation permissions** from **artifact deployment permissions**. A build job generally needs only to read code, fetch dependencies, and write artifacts to a staging area. Only the deploy job needs permission to affect a specific environment. The two jobs should use separate identities, runners, and permission scopes.

## 2. Identifying Trust Boundaries

Trust boundaries appear wherever data, identities, or permissions move from one control domain to another. The table below serves as an initial map for assessing a pipeline.

| Boundary | Key Inputs or Risks | Required Controls |
|---|---|---|
| Repository and workflow | Commits, workflow YAML, build scripts, and release configs can be modified | Branch protection, mandatory reviews, CODEOWNERS for workflows and policies, change checks before merge |
| Trigger events | Fork pull requests, tags, webhooks, schedules, or manual parameters | Classify event trust levels, restrict token permissions, grant no secrets to untrusted flows |
| Control plane and runner | Workflows are orchestrated on execution machines with data or network access | Ephemeral runners, job isolation, patching, network restrictions, and no long-lived stored credentials |
| Dependencies and package registries | Hijacked packages, spoofed dependencies, poisoned caches, or unapproved package sources | Lockfiles, immutable versions, approved registries, signature verification, and dependency scanning |
| Secrets and machine identities | Tokens leaked via logs, processes, environment variables, or compromised runners | Short-lived credentials, secret manager, constrained OIDC, least privilege, and revocability |
| Artifacts and registries | Artifacts replaced, overwritten, or lacking traceable origin commits | Immutable digests, read/write separation, SBOMs, provenance, signatures, and pre-release verification |
| Deployment environments | CI accounts capable of modifying production or bypassing approvals | Per-environment identities, approvals, policy gates, audit logs, and restricted deploy permissions |

Not all pipelines have the same number of boundaries. A system using provider-managed runners, a private registry, and an external deployment platform has different trust domains from self-operated runners and clusters. Map the actual architecture, document the owner of each domain, and trace where credentials travel.

## 3. Protecting Source Code and Workflow Definitions

Workflows are executable code. Anyone editing a workflow can alter build commands, add steps that exfiltrate data, widen token permissions, or invoke a different action. Consequently, workflows, deployment scripts, Dockerfiles, IaC configurations, and policy files affecting releases must be managed as sensitive code.

### Change Controls

- Protect main branches with mandatory reviews, required status checks, and explicit merge rules. Restrict bypass permissions; any exception must have an accountable owner and audit trail.
- Use `CODEOWNERS` or equivalent mechanisms to require responsible owners to review changes in workflow directories, build scripts, runner configs, releases, and deployment configs.
- Require checks to execute from trusted configurations. Never allow a contributor to edit a workflow in their own pull request and alter conditions to bypass security gates.
- Record the reviewed commit SHA and use that SHA as the source identifier across build, provenance generation, and deployment steps.
- Control permissions to create or move release tags. Tag names can be moved; when immutable identification is required, bind releases to the commit SHA and artifact digest.

### Classifying Trigger Events

Pull requests from forks or untrusted contributors must be treated as untrusted inputs. Code content, branch names, pull request titles, filenames, and user-supplied parameters can all contain payloads crafted to manipulate workflows.

A safe pull request testing flow typically has these characteristics:

- Grants only repository read access and the minimal permissions required for testing.
- Passes no production secrets, signing keys, or registry write credentials into the job.
- Runs on ephemeral runners, sharing no workspaces or processes with release jobs.
- Never reuses caches writable by untrusted flows inside privileged release jobs.
- Passes test outputs and necessary artifacts only through a mechanism with origin verification.

Exercise particular caution with mechanisms equivalent to `pull_request_target` in GitHub Actions. This event type can run a workflow in the target repository's permission context. If the workflow checks out or executes code supplied by the pull request while holding target repository permissions or secrets, a contributor can cause untrusted code to run in a privileged context. Use that mechanism only when processing trusted metadata is cleanly separated from executing pull request code, and never check out or run untrusted code in a job holding secrets.

Never interpolate event data directly into shell commands. For example, a pull request title or branch name may contain shell control characters. Pass data through environment variables or validated inputs, quote properly, and accept only a valid allowlist of values. Even when a platform masks secret values in logs, that does not stop malicious scripts from sending secrets over the network.

### Controlling Invoked Workflow Components

Actions, plugins, reusable workflows, and external scripts are pipeline dependencies. If referenced by a mutable tag, the same workflow can execute different code at two points in time. Where supported, pin to a full commit SHA or immutable version; verify origins, review changes, and maintain a regular update process. Use allowlists for permitted components and scope token permissions at the workflow/job level rather than repository-wide.

Example least-privilege permission configuration in GitHub Actions:

```yaml
permissions:
  contents: read

jobs:
  test:
    permissions:
      contents: read
    # Test jobs do not need package write or production deploy permissions.
```

This example illustrates permission declarations; exact permissions must match each job's real needs. If a job must issue an OIDC token, grant `id-token: write` solely to the job that needs it. Avoid broad defaults or `write-all` without explicit justification.

## 4. Isolating and Reducing Runner Privileges

The runner is where workflow commands actually execute. When a job executes pull request code, dependency install scripts, or build tools, the runner can be compromised by malicious inputs. Thus, runners must be treated as a critical security boundary even when workflows have been reviewed.

Core operational principles:

- **Prefer ephemeral runners:** spin up an environment for a single job or a group of jobs at the same trust level, then destroy the environment and workspace. Never allow processes, sensitive files, or credentials to persist for the next job.
- **Separate trust domains:** pull request jobs, release build jobs, and production deploy jobs should run on separate runner pools. Runner labels only select machines; labels do not establish a security boundary if a contributor can target a privileged runner.
- **Reduce OS privileges:** run under non-admin accounts and restrict access to files, processes, container runtimes, and control sockets. Never mount the Docker socket or sensitive directories into jobs that do not need them.
- **Restrict network connectivity:** open only required destinations such as source control, registries, or build services. Unrestricted egress makes it easy for malware to exfiltrate secrets and internal data.
- **Manage patches and configurations:** update runner images, operating systems, toolchains, and agents; remove outdated images, default accounts, and unnecessary services.
- **Store no long-lived credentials on runners:** issue short-lived tokens when jobs need them, constrain audience and subject, and revoke or expire tokens rapidly.
- **Control caches and workspaces:** partition caches by repository, branch, and trust level. Never allow untrusted jobs to write caches reused by privileged jobs without verification.

Self-hosted runners require closer scrutiny because they often have internal network connectivity, system access, and long lifecycles. If they must be used, place runners in segmented networks, use single-use machines/VMs, restrict access rights, monitor behavior, and never run untrusted workloads on the same pool as production deployments. Wiping the workspace after a job is necessary but insufficient if background processes, images, caches, or credentials remain.

## 5. Managing Dependencies and Software Supply Sources

Builds routinely pull hundreds or thousands of direct and transitive packages. Every package is code that can execute during installation, compilation, or testing. Risks therefore include not only known vulnerabilities, but also hijacked packages, lookalike package names, substituted dependencies, and registries returning unexpected content.

A dependency control strategy should combine the following layers:

1. **Lock versions and contents:** maintain lockfiles, use exact versions, and verify checksums/integrity where supported by the ecosystem. For critical dependencies, consider verifying signatures or release origins.
2. **Restrict download sources:** configure approved registries, control internal namespaces, and enforce source priority order. Prevent internal packages from being shadowed by same-named packages on public registries.
3. **Inspect dependencies:** use SCA to detect versions with CVEs, outdated dependencies, and non-compliant licenses. Examine transitive dependencies as well, since overlooked code often sits deep in the dependency tree.
4. **Assess installation behavior:** pay attention to lifecycle scripts, build plugins, compiler extensions, and dynamically downloaded tools. Run installation inside isolated runners without secrets or production write access.
5. **Generate SBOMs:** inventory components entering the artifact, identifying versions and corresponding sources. The SBOM must bind to the artifact digest so recipients know precisely which build it describes.
6. **Manage caches:** caches speed up builds but also serve as a channel transferring data across runs. Share caches only among jobs of the same trust level using proper cache keys; consider purging or rebuilding caches when contamination is suspected.

Dependency scanning does not prove packages are completely safe. Scan results depend on vulnerability databases, package detection accuracy, and scanner configuration. Even for packages without CVEs, source control, immutability, execution privileges, and anomalous behavior must still be governed.

## 6. Protecting Secrets and Workload Identities

Secrets can be API keys, repository access tokens, registry passwords, signing keys, or credentials to modify infrastructure. If an untrusted job can read a secret, no log masking measure can ensure the secret is not stolen: malware can encode or transmit that value over another channel.

Apply the following principles:

- Never store secrets in repositories, configuration files, runner images, logs, artifacts, or caches. Scan for secrets in commits and repository history; when a leak is detected, revoke the credential and assess what was accessed.
- Never grant secrets to fork pull requests or jobs executing untrusted code. Separate public check jobs from jobs requiring internal credentials.
- Retrieve secrets from a secret manager only when genuinely needed, with per-workload read permissions and short lifetimes. Avoid passing secrets across multiple jobs or writing them to files that survive past job exit.
- Disable tracing that can print commands and sensitive environment variables; control third-party tool output. Masking is only an accidental-leak mitigation, not a boundary against malware.
- Use workload identities and OIDC federation to exchange CI identities for short-lived cloud or registry credentials where supported.

With OIDC, merely enabling token issuance is insufficient. The target provider must verify claims such as issuer, audience, repository, branch/tag, workflow, and environment as required. For instance, a production deploy role should trust only one repository, one reviewed release workflow, and one protected environment. Do not configure an overly broad subject allowing any branch or any workflow in the organization to receive production privileges.

Separate identities by task: build jobs can write to a staging registry; signing or attestation jobs may sign only artifacts meeting policy; deploy jobs may deploy only to their assigned environment. If one token leaks, damage is bounded to that job's duty.

## 7. Ensuring Artifacts Have Provenance and Are Not Substituted

Artifacts are what actually get deployed: binaries, packages, container images, frontend bundles, charts, or packaged configs. Names and tags help humans search, yet are insufficient to prove contents. A tag like `latest` or `release` can be updated to point to different content. An artifact's cryptographic digest provides a more stable content identifier.

A sound verification chain includes these components:

- **Build once, deploy across environments:** build the artifact once from an approved commit, then promote the exact digest through staging and production. Never rebuild per environment since outputs may differ.
- **Immutable artifacts:** store artifacts in registries with write access controls, overwrite restrictions, and digest tracking. Allow only the build identity to push new builds to staging; control delete or overwrite permissions separately.
- **SBOM:** describes components inside the artifact, linked to the exact digest and stored with the release record.
- **Provenance:** records from which repository, commit, builder, workflow, parameters, and dependencies the artifact was created. Provenance answers "where and by which process was this artifact built?".
- **Signatures and attestations:** sign artifacts or provenance documents with verifiable identities. An attestation binds a statement (such as build or scan results) to a subject defined by the artifact digest.
- **Verify at consumption:** the deployment system checks the signature, signer identity, provenance, allowed commits, policy, and digest before downloading or running the artifact.

Frameworks like SLSA provide a way to express assurance levels for build processes and provenance. They are useful for evaluating builders, input sources, and tamper resistance. However, generating a provenance file or attaching a "SLSA" label does not automatically prove a process meets a specific level. Assess the actual builder, how attestations are generated, signing identities, and whether the deployer verifies those conditions.

A valid signature does not equate to a safe artifact either. A signature only shows content was signed by the corresponding identity and has not changed since signing. If the signing identity was mis-scoped, or if the signer signs any artifact without checking sources, a signature can still be technically valid without meeting release policy. Thus, verify signature, signer identity, provenance, gate results, and digest together.

## 8. Designing Meaningful Security Gates

A security gate is a policy condition determining whether a change or artifact may proceed. A scanner running successfully does not guarantee a passing gate: the scanner may have failed to parse the project, lacked updated feeds, or merely reported findings without blocking release.

| Checkpoint | Signals to Evaluate | Example Conditions to Proceed |
|---|---|---|
| Before merge | Reviews, branch policies, workflow and secret checks | Valid review present; no newly exposed secrets; sensitive workflows approved by owners |
| During build | SAST, configuration checks, dependencies, and licenses | No findings above policy thresholds; scanners completed and reports saved |
| Before packaging | Container/IaC scans, build configs, and SBOM | Image/config meets baseline; SBOM binds to the exact commit and artifact |
| Before release | Digest, signature, provenance, test results | Source and builder are trusted; artifact digest matches; attestations complete and valid |
| Before deploy | Approvals, target environment, permissions, and runtime policies | Valid actor/approvals; verified digest; deploy identity holds only required permissions |

To make gates trustworthy:

- Clearly define severities, applicability scopes, permitted exceptions, and decision owners. Do not apply a single rigid threshold across all application types without considering exploit context and impact.
- Distinguish "no findings" from "unable to scan." Failing scanners, missing feeds, or unsupported formats must produce a failure state or require explicit resolution; never silently treat them as a pass.
- Archive reports and tool/policy versions so you can explain why a release was permitted.
- Manage exceptions with expiration dates, justifications, scopes, approvers, and remediation plans. Exceptions must not become permanent workarounds.
- Avoid generating excessive unactionable alerts. Track false positives, remediation time, and exception counts to tune rules while preserving protection goals.
- Implement policy as code and review policy changes. Anyone editing a policy should not simultaneously be able to self-approve bypassing that policy in the same flow.

Gates must sit where decisions can be enforced. If scans merely email reports while registries or deploy systems still accept artifacts, those scans are not yet a release barrier.

## 9. Controlling Deployment Operations

Deployment is where the pipeline exercises permissions that directly impact live environments. Treat deploy permissions as special privileges and grant them per environment, application, or resource scope.

- Use dedicated, short-lived deployment identities permitted to modify only necessary resources. Separate permissions for reading state, publishing artifacts, and changing infrastructure.
- Place production behind environment protection or equivalent mechanisms: approval by the designated group, time windows, or change conditions if required by the organization.
- Mandate digest, signature, provenance, and policy verification right before deployment. Never trust an artifact merely because it appears in an internal registry.
- Deploy the exact tested artifact. Record the actual digest pushed into the environment, source commit, and pipeline run ID.
- Separate approval permissions from workflow or policy modification permissions when risk requires independent control.
- Prefer observable and stoppable rollout strategies, such as canary or progressive delivery. Prepare rollback paths to a known, verifiable artifact.
- Emit audit events for initiator, approver, machine identity, environment, artifact digest, policy results, and deployment timestamp.

A secure pipeline never assumes the final job is safe simply because earlier jobs turned green. The deploy job must independently verify the evidence it relies on and reject artifacts failing policy, even when passed from an internal job.

## 10. Connecting Evidence to Audit the Entire Chain

During an incident, operations teams must quickly answer: which commit produced the running build, who reviewed and merged it, which workflow ran, which runner built it, which dependencies were used, what the artifact digest is, who approved it, and which identity deployed it?

To answer these questions, link records using stable identifiers:

`commit SHA → pipeline run ID → builder/workflow identity → artifact digest → attestation → approval → deployment event → environment`

Logs need synchronized timestamps, actors, repositories, refs, run IDs, digests, and policy results. Protect logs against modification or deletion by the deployment identity itself; retain them for durations meeting investigation and audit needs. Avoid printing raw secret values or sensitive data into logs. Saving full job output can be useful, provided access controls and data filtering are enforced.

Beyond logs, monitor anomalies such as new runners appearing, out-of-band workflow edits, abnormally scoped tokens, packages fetched from unfamiliar sources, overwritten artifacts, bypassed gates, or deployments unlinked from valid pipeline runs. Alerts must have accountable owners and response procedures.

## 11. Real-World Scenario: Pull Request Attempting to Steal Secrets

Suppose a contributor opens a pull request modifying a test script. The script is automatically invoked when the pull request arrives. In a weak design, this job uses a long-lived runner, holds a package write token, and can read staging environment secrets. The script can read environment variables or credential files and exfiltrate them externally. Even if the pull request is never merged, secrets may already be exposed.

A secure design handles this scenario across multiple layers:

1. Pull request events are classified as untrusted; the job holds only necessary read permissions and receives no secrets.
2. The job runs on an ephemeral runner separated from the release pool and uses no caches created by privileged jobs.
3. The workflow never executes pull request code in a context carrying target repository or production permissions.
4. Checks run without credentials; tasks requiring write permissions are moved to the release workflow after changes are reviewed and merged.
5. Release jobs use OIDC identities bound to repository, ref, workflow, and environment; tokens exist only as long as needed.
6. Artifacts are signed and carry provenance; deployment verifies evidence and digest before altering production.

If a secret exposure is detected, revoke or rotate the credential, identify accessed jobs and resources, inspect logs/egress, assess whether artifacts were tampered with, and update policies to block the attack path from recurring. Simply deleting the secret line from logs or closing the pull request does not remediate a stolen credential.

## 12. Example Pipeline Model by Trust Level

The configuration below is **pseudocode illustrating policy**, not syntax runnable directly on a specific CI platform. When implementing, map each condition to the corresponding controls of the CI system, registry, and target platform.

```yaml
pipeline:
  pull_request:
    trust: untrusted
    runner: ephemeral-isolated
    secrets: none
    permissions:
      source: read
      production: none

  build_after_merge:
    source: reviewed_commit_sha
    runner: isolated-release-pool
    permissions:
      source: read
      staging_artifact_registry: write
      production: none
    outputs:
      - immutable_artifact_digest
      - sbom
      - build_provenance

  attest:
    identity: short_lived_workload_identity
    require:
      - approved_builder
      - source_commit_recorded
      - artifact_digest_recorded
    outputs:
      - signed_attestation

  deploy_production:
    runner: isolated_deployment_pool
    identity: environment_scoped_deployer
    require:
      - protected_environment_approval
      - artifact_signature_valid
      - provenance_matches_reviewed_commit
      - security_policy_passed
    artifact: same_digest_as_build
    permissions:
      target_environment: minimum_required
```

The core point of this model is that pull request jobs hold no secrets; build jobs hold no production permissions; evidence is generated alongside the artifact; and deploy jobs hold a dedicated identity, proper approvals, and verify the exact built digest. A real system may need additional test, signing, scanning, or release jobs, yet every new job must have an explicit purpose and justified permissions.

## 13. Adoption Roadmap for a Development Team

Pipelines can be hardened in the following order, starting where permissions carry the highest impact:

1. **Map permissions:** list workflows, triggers, runners, secrets, registries, artifacts, and deploy accounts. Document which jobs can write packages or change production.
2. **Lock down pipeline entry points:** enable branch protection, workflow reviews, token permission limits, and isolate untrusted pull request flows.
3. **Isolate execution:** move sensitive jobs onto ephemeral runners, segment pools by trust level, restrict networking, and remove long-lived credentials from build machines.
4. **Control dependencies:** standardize lockfiles, registries, caches, SCA, and SBOMs; handle risky dependencies per policy.
5. **Generate release evidence:** bind digests, provenance, and signatures to artifacts; store builder and source commit metadata.
6. **Verify at deployment:** use per-environment identities, production approvals, and artifact checks prior to deployment.
7. **Audit and rehearse:** test commit-to-environment traceability, run drills for leaked tokens or swapped artifacts, and update response procedures.

Do not judge protection solely by the number of integrated tools. A pipeline packed with scanners yet granting production write tokens to every pull request still carries critical risk. Measure by verifiable conditions: jobs not needing permissions hold none; released artifacts trace back to commits and builders; deployment rejects artifacts lacking sufficient evidence; and every exception has an owner.

## 14. Pipeline Review Checklist

- [ ] Release branches and sensitive workflows have reviews, owners, and an audit trail.
- [ ] Untrusted events do not receive secrets or unnecessary write permissions.
- [ ] Actions, reusable workflows, and dependencies are pinned/source-controlled.
- [ ] Runners are isolated by trust level, short-lived, and retain no credentials post-job.
- [ ] Caches do not create a data path from untrusted jobs to privileged jobs.
- [ ] Secrets are issued just-in-time, per workload, with short lifetimes and narrow scopes.
- [ ] Build, signing, and deploy jobs have separated identities and permissions.
- [ ] Artifacts have immutable digests, SBOMs, and appropriate provenance.
- [ ] Deployment systems verify signatures, signers, provenance, policies, and digests.
- [ ] Security gates distinguish pass, fail, and unable-to-check; exceptions are time-bound.
- [ ] Production has approval controls and audit events tied to the actual artifact.
- [ ] Any deployment can be traced back to commit, pipeline run, builder, and approver.

## Conclusion

Securing a CI/CD pipeline means securing the chain of permissions capable of turning a source code change into an action in production. Source and workflow controls govern who may alter the process; runners and dependencies determine which code executes; secret management limits which identities a job can assume; provenance and signatures prove how artifacts were built; and security gates plus deployment verification decide which artifacts are allowed into environments.

When every boundary enforces least privilege, inputs are classified by trust level, and evidence is verified end to end, the pipeline becomes a controllable and auditable delivery path. A passing run then carries clear meaning: right source, right process, right artifact, and right authorized permissions.
