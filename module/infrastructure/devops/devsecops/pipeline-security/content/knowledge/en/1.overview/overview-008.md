# Defense in Depth and Limitations of a Single Verification Tool

A CI/CD pipeline is part of the software production system with access to source code, package repositories, build systems, deployment secrets, and live runtime environments. A modified workflow, a hijacked dependency, or a compromised runner can corrupt build outputs and introduce malicious code into a release. Consequently, protecting a pipeline must cover the entire path from commit to deployment while controlling who is permitted to perform each step and how artifacts are proven to be produced.

Defense in depth combines preventive, detective, verification, and auditing measures. Each layer addresses a distinct group of risks; together they form independent checkpoints so a single failure or tool blind spot does not automatically become a release incident. Code scanning tools are useful components, yet they cannot replace privilege management, runner protection, artifact provenance verification, or deployment controls.

## 1. Why the Pipeline Must Be Protected as a Critical Asset

A pipeline routinely performs operations across varying trust levels: fetching source code, running contributor-submitted code, downloading dependencies, compiling, packaging, pushing artifacts to registries, and deploying under identities with environment permissions. Pipelines can hold tokens, signing keys, registry credentials, or authority to request temporary identities from cloud providers. This makes pipelines attractive targets: compromising a pipeline can allow attackers to bypass controls enforced on the application itself.

Scenarios to account for include:

- An untrusted pull request edits a workflow or supplies inputs that cause shell commands to execute unexpectedly.
- A direct or transitive dependency is substituted, its publisher account is hijacked, or it contains malicious code.
- A shared runner retains data, tokens, or processes from an earlier job; code in a subsequent job can harvest them.
- A job holds broader registry write or deployment permissions than needed, turning job compromise into environment compromise.
- An artifact is swapped after verification, or the deployed artifact is not the one that passed security gates.
- Secrets appear in logs, environment variables, caches, intermediate artifacts, or diagnostic command output.
- A deployment runs under a shared account, preventing attribution of requester, artifact, and approval decision.

Protection goals encompass secret confidentiality, code and artifact integrity, build service availability, and traceability of a release back to the exact source and process that created it. Both intentional attacks and misconfigurations must be considered, because an overly broad permission or a skipped verification step can produce equivalent damage.

## 2. Identifying Trust Boundaries

A trust boundary is where data, identities, or permissions move from one control domain to another. In pipelines, boundaries commonly emerge when contributor code enters the CI system, when runners fetch external dependencies, when jobs push artifacts to registries, and when CI requests deployment authority.

```mermaid
flowchart LR
    A[Commit and pull request] --> B[CI/CD workflow]
    B --> C[Runner and job environment]
    C --> D[Dependencies and build tools]
    D --> E[Artifact and SBOM]
    E --> F[Release registry]
    F --> G[Deployment checks and approval]
    G --> H[Target environment]
    B -. permissions and policy .-> C
    C -. scoped secrets .-> D
    E -. signature and provenance .-> F
    F -. digest verification .-> G
```

The diagram is a generalized model; a given platform may merge or split steps. What matters is identifying which points ingest untrusted inputs, which can access secrets, which can write artifacts, and which hold permission to modify environments. Never assume all jobs in the same workflow share the same trust level. For example, a job verifying a pull request from a fork typically needs code read access and test execution, whereas a release job needs registry write access. Those two jobs have different permission requirements and isolation needs.

At each boundary, answer four questions: which data crosses; which identity performs the action; which permissions travel with it; and what evidence confirms the data or action was verified. If these cannot be answered, that boundary is not adequately controlled.

## 3. Defense-in-Depth Layers Across the CI/CD Lifecycle

| Layer | Primary Risks | Controls | Evidence to Retain |
|---|---|---|---|
| Source code and branches | Malicious or unreviewed changes | Branch protection, mandatory reviews, control over merge rights, workflow change checks | Commits, reviewers, check statuses, merge history |
| Workflow definitions | Workflows altered to steal secrets or grant excessive permissions | Workflow reviews, minimal default permissions, pinned action/plugin versions, control over shared workflows | Workflow versions, config changes, execution identities |
| Runners | In-job code hijacks runner or reads another job's data | Ephemeral runners, job isolation, environment cleanup, network and OS privilege limits | Runner ID, runner image, runtime duration, isolation config |
| Dependencies and tools | Hijacked or vulnerable packages | Lockfiles, version pinning, SCA, package source checks, SBOMs | Versions, digests, download sources, check results |
| Secrets and identities | Credential leaks or over-scoped privilege usage | Secret manager, short-lived tokens, OIDC where suitable, per-job and per-environment permissions | Identities, permission scopes, lifetimes, sanitized access logs |
| Artifacts | Replaced artifacts or untraceable origins | Immutable digests, artifact signing, provenance, pre-release verification | Digests, signatures, attestations, source commits, builder metadata |
| Deployments | Deploying wrong or unauthorized artifacts | Environment approvals, policy checks, dedicated deploy identities, artifact verification | Requester, approver, artifact digest, environment, and outcome |
| Monitoring and auditing | Inability to detect or investigate incidents | Centralized logging, permission-change alerts, event retention, incident response procedures | Events, timestamps, job correlations, decisions, and remediation actions |

Layers must reinforce each other. For instance, SCA can detect vulnerable dependency versions, yet cannot stop a runner from being hijacked. Artifact signatures can prove an artifact matches a signing key, yet do not by themselves prove source code is safe. Deployment approvals govern release decisions, yet do not replace verifying the approved artifact.

## 4. Limitations of a Single Verification Tool

Every tool observes only a slice of the system based on specific data, rules, and execution timing. A clean result means the tool found nothing within its scope and detection capability; it does not mean the pipeline is secure.

| Tool or Technique | Helps Detect | Cannot Guarantee on Its Own |
|---|---|---|
| SAST (Static Application Security Testing) | Certain source code bugs, dangerous data flows, insecure coding patterns | That runners were not hijacked, secrets did not leak, workflows were unedited, or artifacts were unswapped |
| SCA (Software Composition Analysis) | Dependencies with known vulnerabilities, policy-violating licenses, or bad versions | That unflagged packages are benign, release sources are trustworthy, or dependencies were unchanged post-scan |
| Secret scanning | Certain credentials or secret-like strings in scanned code and history | That secrets do not appear in logs, caches, env vars, or systems outside scan scope |
| Container and IaC scanning | Image vulnerabilities, policy-violating infrastructure configs | That images were built from the exact commit, registries are uncompromised, or deploy permissions are bounded |
| DAST (Dynamic Application Security Testing) | Certain insecure behaviors of a running application | That source and pipeline were untampered, or that all application paths and states were exercised |
| Artifact signatures | That an artifact matches the signing key and has not changed since signing | That the artifact contains no malware, the signing key was not abused, or the build process was trustworthy |
| SBOM | Component inventory recorded at generation time | That the list is complete and accurate if collection failed, or that components have no vulnerabilities |

A tool can also miss issues by scanning the wrong directory, failing to recognize a language, lacking updated vulnerability feeds, failing to resolve transitive dependencies, or missing runtime behavior. Tools can also produce false positives, training developers to ignore results. Therefore, clearly define scan scope, rule versions, execution timing, result ownership, and alert handling workflows.

Never sum tool counts to infer security posture. Two tools checking the same signal type can still miss the exact same risk. The value of defense in depth lies in each control addressing a distinct failure mode and remaining independently verifiable.

## 5. Protecting Source Code and Workflow Definitions

Workflow code can control runners, access secrets, and release software. Consequently, pipeline file edits must be reviewed with the same rigor as application code—especially changes to permissions, triggers, runners, tool-download steps, or deployment steps.

Required practices include:

- Protect main branches with mandatory reviews, automated checks, and limits on who can merge or bypass rules.
- Designate individuals or teams responsible for reviewing workflow files and security configurations; require additional reviews when permissions or release paths change.
- Pin actions, plugins, and reusable workflows to immutable versions or verified commits. Inspect version changes before updating.
- Declare least-privilege permissions per job. Jobs that only read code need no package write permissions; deploy jobs must not inherit all permissions of test jobs.
- Treat pull request inputs as untrusted data. Avoid interpolating user-controlled content directly into shell commands; pass data through safe parameters and validate formats.
- Never run workflows with release permissions on untrusted content. Separate triggers checking fork code from controlled release triggers.

For example, a pull request can run linting, unit tests, and SAST on an ephemeral runner with read-only permissions. Only after changes are reviewed and merged into a protected branch does the release pipeline run jobs with registry write permissions. This separation limits blast radius if test code in the pull request behaves maliciously.

## 6. Protecting Runners and Execution Environments

Runners are where code executes. A shared runner that preserves workspaces or credentials across jobs can turn one compromised job into a stepping stone for the next. For self-managed runners, govern the host machine, OS image, service accounts, networking, patches, and teardown mechanisms.

Prefer ephemeral runners for sensitive jobs: provision a fresh environment per job, grant only needed permissions, revoke credentials, and destroy the environment upon completion. If long-lived runners are unavoidable, isolate by trust level, avoid running unrelated jobs concurrently under the same account or workspace, sanitize data, and rebuild runners periodically. Simply deleting the working directory is insufficient if processes, caches, sockets, or credentials linger elsewhere.

Restrict network connections to required destinations. Compilation jobs may need access to approved dependency repositories, yet rarely need access to management networks or production endpoints. Monitor changes to runner images, OS privileges, and network configs. Never place production secrets on runners meant solely for routine testing.

## 7. Managing Dependencies and Build Tools

Dependencies are part of the software supply chain. A single direct package can pull in many transitive dependencies; a build tool or workflow action can also execute code with the job's privileges. Thus, dependency inventories must encompass application libraries, plugins, actions, base images, compilers, and installers.

Use lockfiles and controlled versions so builds yield reproducible dependency resolutions. For critical dependencies, record source, version, and digest; verify checksums or signatures when provided by the ecosystem. Use internal registries or proxies with storage policies, source controls, and the ability to block unapproved packages. Avoid fetching the latest script from an unpinned URL and executing it directly on the runner.

SCA matches components against known vulnerability data. SBOMs provide component inventories to investigate and assess impact when new vulnerabilities are disclosed. Both rely on input data quality: missing lockfiles, dynamic downloads during build steps, or unrecognized formats degrade accuracy. Generate SBOMs from traceable artifacts or build processes and store them alongside version and digest metadata.

## 8. Protecting Pipeline Secrets and Identities

Secrets should be granted on a least-privilege basis: right job, right environment, right action, and shortest possible lifetime. Never use one long-lived token with administrative rights across every workflow. Where supported by the platform, prefer federated identities and short-lived credentials, such as OIDC so jobs request conditional tokens from target systems. Constrain token issuance by repository, branch, workflow, environment, or platform-verifiable attributes.

Never grant release secrets to fork pull requests or untrusted content. Separate testing secrets from production secrets. Avoid writing secrets into configuration files, command-line arguments, artifacts, caches, or logs. Log masking is only an auxiliary layer: it may fail to recognize transformed, encoded, or split values. If secret exposure is suspected, revoke or rotate the credential, inspect access logs, and assess which systems that credential could access.

Every machine identity requires an owner, purpose, permission scope, lifetime, and revocation procedure. Log token issuance and sensitive actions so you can determine which job used which identity. Never share deployment identities across multiple applications if doing so undermines scope limits or traceability.

## 9. Ensuring Artifact Integrity and Provenance

Artifacts must be identified by digest, stored in registries with write access controls, and protected against silent overwrites. Whenever possible, build once and promote that exact artifact across environments. Do not recompile separately for production after testing a different build, because two builds can pull different dependencies, parameters, or source revisions.

Signatures and attestations add evidence about artifacts. Signatures allow verifying whether an artifact matches a signing key. Attestations or provenance describe how an artifact was produced—such as source commit, workflow, builder, dependencies, and output digest. Deployment systems must verify signatures, signer identities, and provenance attributes against policy before accepting an artifact.

This evidence is meaningful only when signing keys and evidence-generation processes are protected. If a runner is compromised and allowed to sign arbitrarily, a valid signature can still attach to a malicious artifact. Therefore, separate build permissions from signing or release permissions where appropriate, restrict identities permitted to sign, protect keys, and audit key usage. Verification must bind to the exact digest of the artifact about to be deployed.

## 10. Designing Operational Security Gates

A security gate is a condition determining whether the pipeline may advance. Effective gates require clear policies, trustworthy check data, and accountable owners. Gates can be placed across stages:

1. **Before merge:** formatting checks, tests, SAST, secret scanning, and workflow change policies.
2. **During build:** dependency verification, build configuration checks, SBOM generation, and provenance recording.
3. **Before release:** artifact or image scanning, digest, signature, and provenance verification; applying agreed risk thresholds.
4. **Before deployment:** target environment checks, required approvals, deployment identity, and release eligibility of the artifact.

Not every alert requires the same response. Policies can weigh severity, exploitability, exposure, impact scope, and mitigating controls. For example, a critical vulnerability in a network-reachable component on the main execution path may block release; lower-risk alerts may open a ticket with a remediation SLA. Criteria must be codified into policy so teams apply them consistently.

Exceptions require justification, an accountable owner, scope, compensating controls, and an expiration date. Never turn alert bypassing into a default habit or allow change authors to self-approve their own exceptions. Upon expiration, the pipeline must re-evaluate rather than accepting exceptions indefinitely.

Gates must also define behavior when scanning services are unavailable. For high-impact mandatory checks, policy should specify when the pipeline halts, when an emergency process may proceed, and what follow-up evidence must be supplied. Avoid "no result counts as pass" configurations because an unknown state can be mistaken for safety.

## 11. Controlling and Auditing Deployment Steps

Deployment is when the pipeline exercises privileges directly impacting live services. Separate dev, staging, and production environments; enforce dedicated access conditions on production; require risk-appropriate approvals; and use narrowly scoped deployment identities. Approvals should bind to a specific version or digest so someone cannot approve one artifact while the pipeline deploys another.

A useful deployment record should state who or which workflow requested deployment, who approved it, timestamp, target environment, source commit, artifact digest, workflow version, signature/provenance verification results, and deployment outcome. Logs must be protected against modification by the deployment identity itself. During incidents, these records trace impact scope and identify artifacts requiring revocation.

For emergency deployments, still record the actor, justification, change scope, and post-incident review step. Emergency procedures must never become a routine bypass around checks and approvals.

## 12. Example of a Multi-Layered CI/CD Flow

The flow below illustrates combining control layers. This is a reference model; exact step names and configuration depend on the CI/CD platform in use.

```yaml
pull_request:
  runner: ephemeral-untrusted
  permissions:
    source: read
  steps:
    - validate_workflow_changes
    - lint_and_test
    - sast_scan
    - secret_scan
  secrets: none

protected_branch_build:
  runner: ephemeral-build
  permissions:
    source: read
    artifact_registry: write
  steps:
    - checkout_reviewed_commit
    - resolve_locked_dependencies
    - dependency_scan
    - build_once
    - generate_sbom_and_provenance
    - scan_artifact
    - sign_artifact_with_scoped_identity
    - publish_immutable_digest

production_deploy:
  runner: ephemeral-deploy
  permissions:
    artifact_registry: read
    production_deploy: scoped
  steps:
    - verify_artifact_digest_signature_and_provenance
    - evaluate_release_policy
    - require_environment_approval
    - deploy_the_verified_digest
    - record_deployment_evidence
```

The key point in this example is that three permission domains are separated. Pull requests hold only code read permissions and receive no secrets. The build job may publish artifacts yet holds no production deployment permissions. The deployment job only reads published artifacts, verifies evidence, and deploys the exact approved digest. In real implementations, permissions can be issued via short-lived tokens and must be bound to the corresponding workflow or environment identity.

## 13. Operations, Measurement, and Continuous Improvement

Defense in depth must be maintained as repositories, dependencies, runners, and platforms evolve. Operations teams should periodically review workflow permissions, machine identities, secrets, self-managed runners, pinned actions/plugins, registries, and gate rules. When an advisory hits a dependency or tool, determine whether released artifacts contain the affected component using SBOMs and provenance.

Metrics that help evaluate operational quality include:

- Percentage of repositories enforcing mandatory reviews for workflow and security configuration changes.
- Percentage of sensitive jobs running on ephemeral runners with restricted permissions.
- Percentage of dependencies with locked versions and source or digest metadata.
- Percentage of released artifacts with verifiable SBOMs, signatures, and provenance.
- Remediation time for critical alerts and count of overdue exceptions.
- Percentage of production deployments traceable to digest, commit, workflow, and approver.

Metrics must reflect coverage and evidence quality, not simply tool run counts. For instance, rising scan counts mean little if jobs can be bypassed or results do not bind to deployed artifacts. Rehearse scenarios such as leaked secrets, compromised runners, or substituted artifacts to test credential revocation, release halting, impact scoping, and service recovery.

## 14. Principles for Application

When designing or reviewing a pipeline, trace the flow from commit to target environment and identify trust boundaries at each step. For every step, document inputs, identities, permissions, secrets, outputs, and evidence. Then apply appropriate control layers: protect source and workflows; isolate runners; control dependencies; constrain secrets; build immutable artifacts with provenance; enforce security gates; and audit deployments.

Any single verification tool answers only questions within its scope. Pipeline protection depends on whether technical controls, access rights, approval processes, and audit evidence connect seamlessly. When one layer fails, another layer must remain independent enough to detect, block, or contain the impact before changes reach production.
