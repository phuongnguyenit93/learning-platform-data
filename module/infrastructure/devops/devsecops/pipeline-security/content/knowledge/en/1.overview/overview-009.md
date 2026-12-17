# Learning Sequence from Threat Modeling to Verifying Protective Controls

## Objective and Scope

This lesson presents a verifiable sequence for building CI/CD pipeline protection capabilities: understanding the pipeline and assets to protect, creating a threat model, translating each risk into security requirements, implementing controls, and verifying them through technical evidence and deployment audits.

The scope belongs to the **DEVSECOPS_PIPELINE_SECURITY** module. Content covers trust boundaries from source code and workflow definitions to execution identities, runners, dependencies, secrets, artifacts, and release environments. The objective is to safeguard confidentiality, integrity, availability, and traceability across the entire software supply chain.

After studying this lesson, learners will be able to:

- Map data flows and identify trust boundaries in a real-world pipeline.
- Describe assets, threat actors, entry points, and attack paths relevant to a pipeline.
- Prioritize risks based on impact and exploitability in a specific context.
- Map risks to requirements and controls at the right pipeline layers.
- Design security gates with explicit, testable criteria and exception handling mechanisms.
- Verify artifact origin and integrity before deployment.
- Collect evidence proving controls actually work, rather than relying merely on configurations or green pipeline statuses.

## 1. Starting by Understanding the Pipeline

A threat model is useful only when it accurately describes the operating system. Before picking scanning tools or adding check steps, map the pipeline from when a code change is proposed until software is deployed.

A typical flow may consist of:

1. A developer creates a commit or pull request.
2. The code hosting platform receives the event and evaluates branch policies.
3. The orchestrator reads the workflow and decides which jobs run.
4. A runner checks out code, installs dependencies, compiles, and runs tests.
5. Verification steps analyze code, configurations, dependencies, and images.
6. The pipeline packages artifacts, generates metadata or attestations, and pushes to a registry.
7. The release process approves the version, verifies the artifact, and deploys to the target environment.
8. Systems record logs, preserve evidence, and support traceability during incidents.

Do not treat the steps above as a single trust zone. Every time data, permissions, or outputs pass from one component to another, a boundary needing protection can emerge.

### 1.1. Inventorying Assets

Specify which assets carry value and the consequences if each asset is read, altered, replaced, or disrupted.

| Asset | Value to Protect | Example Impact if Compromised |
|---|---|---|
| Source code and commit history | Integrity, ownership | Malicious code injection or unauthorized changes |
| Workflows and pipeline configs | Integrity, execution rights | Self-granting elevated privileges or skipping checks |
| Job identities and tokens | Access scope, lifetime, boundaries | Reading other repositories or unauthorized releases |
| Runners and build environments | Isolation, integrity | Malicious job hijacking runner or stealing data from another job |
| Dependencies and build tools | Authenticity, integrity | Installing substituted packages or supply chain malware |
| Secrets and signing keys | Confidentiality, usage rights | Exposed login credentials or forged signatures |
| Artifacts and build metadata | Integrity, origin | Releasing a binary different from the tested binary |
| Registries and deploy environments | Write access, deploy access | Replacing packages or deploying unapproved versions |
| Logs and audit evidence | Completeness, tamper resistance | Inability to determine who did what and when |

The inventory should indicate owners, storage locations, retention periods, read/write permissions, and dependent systems. For example, a token may be issued by the CI platform yet grant registry access; both the token issuer and the registry then belong in the model's scope.

### 1.2. Mapping Data Flows and Trust Boundaries

On the diagram, capture at minimum:

- **Components:** code repositories, CI system, runners, dependency stores, secret manager, registries, approval systems, and deployment environments.
- **Data flows:** commits, workflow parameters, dependencies, secrets, logs, artifacts, signatures, and attestations.
- **Identities:** users, service accounts, job tokens, workload identities, and deployment accounts.
- **Boundaries:** from the Internet into the code platform; from pull requests to runners; between jobs and runners; from runners to registries; between build pipelines and deploy pipelines; between staging and production environments.
- **Decision points:** who holds authority to approve, issue tokens, write artifacts, sign builds, and deploy.

A minimal diagram can be represented as follows:

```mermaid
flowchart LR
    Dev["Developer"] --> Repo["Code repository and review"]
    Repo --> CI["CI orchestrator and workflows"]
    CI --> Runner["Isolated runner"]
    Runner --> Deps["Dependency store"]
    Runner --> Scan["Security checks"]
    Runner --> Build["Build and packaging"]
    Build --> Attest["Metadata and attestation"]
    Attest --> Registry["Artifact registry"]
    Registry --> Gate["Approval and verification"]
    Gate --> Deploy["Deployment environment"]
    CI --> Logs["Logs and audit"]
    Runner --> Logs
    Gate --> Logs
```

This diagram is a starting point, not a finished implementation blueprint. Add paths carrying secrets, tokens, caches, intermediate artifacts, and real network connections. Specifically mark which flows carry data controlled by external users, such as pull request content, branch names, commit titles, or build parameters.

## 2. Building the Threat Model

A threat model answers four questions: what needs protection, who can affect it, which paths can they enter through, and what happens if controls fail.

### 2.1. Identifying Actors and Assumptions

Potential actors include:

- External users opening pull requests or issues containing data ingested into workflows.
- Compromised developer accounts.
- Users with code write permissions who lack release permissions.
- Compromised third-party dependencies or actions.
- Malicious jobs running on shared or self-managed runners.
- Operators with permissions to alter CI, registry, or deployment environment configs.
- Attackers who have obtained tokens or secrets from logs, caches, or build machines.

Document the model's assumptions explicitly. For instance: are runners reused between jobs; do fork pull requests run with secrets; how long do tokens live; can artifacts be overwritten; can approvers self-approve their own changes? Wrong assumptions often cause models to miss critical attack paths.

### 2.2. Finding Entry Points and Attack Paths

Entry points are not just login interfaces. For pipelines, they also include:

- Workflow trigger events and event-supplied data fields.
- Workflow files, build scripts, Dockerfiles, Makefiles, and IaC configurations.
- External actions, plugins, images, packages, and install scripts.
- Caches, workspaces, volumes, and directories shared across jobs.
- Tokens, secrets, environment variables, and cloud credentials.
- APIs of registries, artifact stores, and deployment systems.
- Approval rights, branch protection rules, and environment protection rules.

Trace an attack path from entry point to target asset. Example: pull request data is interpolated into a shell command; the command is manipulated; the job reads a token with package write access; the token is used to replace an artifact. The model must record prerequisites, permissions held by the job, and evidence capable of detecting that behavior.

### 2.3. Classifying Threats

STRIDE can be used as a prompting checklist combined with data-flow and effective-permission analysis:

| Category | Pipeline Questions | Example |
|---|---|---|
| Spoofing | Can a component impersonate a user, job, or build source? | A job uses credentials belonging to another service account |
| Tampering | Can code, workflows, dependencies, or artifacts be altered? | An artifact is substituted after the testing step |
| Repudiation | Can we prove who triggered, approved, and deployed? | Missing logs linking commits to deployment runs |
| Information Disclosure | Can secrets, tokens, or internal data leak out? | Secrets appear in logs or caches |
| Denial of Service | Can a job exhaust runners, quotas, or registries? | A workflow spawns excessive jobs or downloads unbounded data |
| Elevation of Privilege | Can a job gain higher permissions than needed? | A test job holds a production release token |

Do not force every risk into a single label. One scenario can simultaneously involve tampering, information disclosure, and elevation of privilege.

### 2.4. Writing Testable Threat Scenarios

Each scenario should follow a clear structure:

- **Target asset:** what needs protection.
- **Preconditions:** required privileges and state.
- **Attack path:** steps that can lead to compromise.
- **Impact:** consequences to code, artifacts, secrets, or environments.
- **Existing controls:** measures currently in place.
- **Required evidence:** data proving the control genuinely works.

Example:

| Scenario | Attack Path | Impact | Verification Questions |
|---|---|---|---|
| Workflow edited to gain high privileges | Modify workflow via pull request and trigger a job with write access | Unauthorized package release | Do workflow changes require review? Are job permissions restricted? |
| Dependency substituted | Package version or source changes between two builds | Build contains unwanted code | Are lockfiles and checksums verified? |
| Runner retains data | Untrusted job writes data into shared workspace or cache | Subsequent job reads tokens or internal code | Is the runner destroyed or wiped after the job? |
| Secret exposed | Job prints env vars or sends data over network | Loss of cloud or registry access | Are secrets issued per job and revocable? |
| Artifact swapped | A different artifact enters the deploy step | Unverified code gets released | Does deploy verify digest and attestation? |

### 2.5. Prioritizing Risks

Evaluate across at least two dimensions:

- **Impact:** severity of damage if the scenario succeeds, considering affected systems, data, customers, and recoverability.
- **Likelihood:** ease of reaching the entry point, exploitation complexity, available privileges, and component exposure.

A qualitative low / medium / high matrix can align remediation priorities. Document the rationale and assumptions behind each rating; never treat a single numeric score as objective truth. Attack paths leading to production release privileges, signing key exposure, or artifact substitution usually warrant high priority due to their wide blast radius.

## 3. Translating Risks into Security Requirements

A risk turns into engineering work only when expressed as requirements and acceptance criteria. Write requirements around desired, observable, and testable outcomes.

| Objective | Verifiable Requirement |
|---|---|
| Reduce privileges | Each job receives only the read/write permissions needed for its task; release permissions appear only on release jobs |
| Isolate execution | Untrusted jobs cannot read workspaces, secrets, or credentials of other jobs |
| Protect sources | Changes to workflows and sensitive configs must be reviewed per policy |
| Control dependencies | Dependencies have locked versions, identified sources, and policy-driven checks |
| Protect secrets | Secrets are granted only to required jobs and environments, are time-bound, and are revocable |
| Secure artifacts | Artifacts carry immutable digests, build origin, and verifiable authenticity evidence |
| Prevent bad releases | Deployments accept only artifacts that passed gates and satisfy provenance policy |
| Traceability | Commits, workflows, identities, build runs, artifacts, and deployments can be linked |

Each requirement should have an owner, applicability scope, verification method, retained evidence, and failure handling. If you cannot define what evidence proves a requirement is met, the requirement is not yet concrete enough.

## 4. Protecting Each Layer of the Pipeline

### 4.1. Source Code and Workflow Definitions

Workflows are code with authority over the build environment. Anyone permitted to edit workflows can change run commands, token permissions, data destinations, and release conditions.

Key measures:

- Protect main branches with mandatory reviews, status checks, and rules denying force pushes.
- Use CODEOWNERS or equivalent controls to require responsible owners to review edits to workflows, build scripts, deployment configs, and security policies.
- Inspect changes to permissions, secrets, runners, actions, and trigger conditions as part of reviews.
- Declare minimal default permissions; grant write or release permissions solely to jobs that genuinely need them.
- Lock external actions, plugins, and images to immutable versions or trusted commit digests; update via review.
- Disable persisting unnecessary credentials after checkout where supported by the platform.
- Never pass untrusted pull request data directly into shell commands or executable expressions.
- Never grant release secrets to workflows running from forks or untrusted contexts.
- Separate workflows testing untrusted code from privileged release workflows.

A common mistake is interpolating branch names, pull request titles, or commit messages directly into command strings. Such data must be treated as untrusted input. Prefer passing it through properly handled environment variables, validate formats, and avoid building shell command strings. For complex data, use structured parameters or input files instead of dynamic command generation.

### 4.2. Job Identities, Tokens, and Permissions

Never use one long-lived, broadly privileged credential for all jobs. Permissions should bind to the job's identity, the repository or resource scope required, and execution duration.

- Use short-lived tokens issued by the platform or identity provider whenever possible.
- Prefer workload identity / OIDC to exchange job identity for short-lived cloud credentials instead of storing long-lived cloud keys in secrets.
- Constrain audience, subject, repository, branch, environment, and release conditions in the provider's trust policy.
- Separate build, artifact signing, and deployment identities. A standard build job should not hold production deployment permissions.
- Revoke or expire credentials post-job; never write tokens to artifacts, caches, or logs.
- Review permissions periodically and inspect permissions inherited from organization, project, runner group, and service account levels.

Verify the effective permissions granted to a job rather than merely reading the intended configuration. An organization-level default permission can widen effective scope beyond local settings.

### 4.3. Runners and Build Environments

Runners execute code from repositories and dependencies. Therefore, runners represent a critical trust boundary.

- Prefer single-use runners or ephemeral build environments destroyed after job completion.
- Isolate untrusted jobs from release jobs and from runners with internal network access.
- Never share workspaces, processes, credentials, Docker sockets, or sensitive volumes across jobs with different trust levels.
- Clean temporary data, caches, and credentials; understand which caches can be written by untrusted code.
- Keep operating systems, runner images, compilers, and build tools updated; install only needed components.
- Restrict administrative privileges on runners; never run normal jobs as root unnecessarily.
- Restrict outbound network connections to required destinations. Log and investigate anomalous connections.
- For self-hosted runners, partition runner pools by trust level and access rights; never accept untrusted jobs on runners with internal system access.

Post-job checks must verify runners were properly destroyed or wiped. Deleting only the checkout folder is insufficient if background processes, credentials, containers, or caches survive.

### 4.4. Dependencies and Build Tools

Dependencies are code executed during the build. Protecting dependencies requires governing package identity, version, download source, and update timing.

- Use lockfiles and reproducible installation modes to prevent unexpectedly picking up new versions.
- Prefer explicit versions and checksums or digests where supported by the ecosystem.
- Restrict permitted registries and package sources; avoid fallback configurations to unverified sources.
- Scan dependencies for vulnerabilities and monitor security advisories post-release.
- Use SBOMs to inventory artifact components, versions, and dependency relationships.
- Inspect install scripts and plugins capable of executing code during resolution or build.
- Update dependencies via reviewed pull requests with testing and rollback capability.
- Record versions of compilers, base images, actions, and packaging tools for reproducibility or investigation.

Vulnerability scanning does not prove dependencies are completely safe. It identifies known issues. Source controls, integrity checks, execution restrictions, and traceability still need enforcement.

### 4.5. Secrets and Sensitive Data

Secrets include tokens, passwords, API keys, certificates, signing keys, and cloud credentials. Masking values in log UIs is no substitute for permission controls.

- Store secrets in a secret manager or platform-managed secret vault; never commit them to repositories or bake them into images.
- Grant secrets only to jobs and environments that need them; limit read access and lifetimes.
- Never grant production secrets to jobs running on untrusted code.
- Avoid passing secrets via command-line arguments, URLs, outputs, or artifacts.
- Never print entire environments; never enable debug modes that could expose sensitive variables.
- Use OIDC or short-lived credentials instead of static secrets when supported by target systems.
- Scan for secrets in code history and pull requests; when exposure is detected, immediately revoke and rotate credentials.
- Record which identity used a secret and which resource was accessed, without writing raw secret values to logs.

Treat a secret as compromised if it appears in logs, artifacts, caches, tickets, or shared records, even if later deleted. Incident response must start with revoking credentials and assessing access scope before cleaning saved records.

### 4.6. Artifacts, Provenance, and Signatures

Artifacts are outputs crossing the boundary from build to release. We must prove which artifact was built, from which code, by which workflow, and which checks it passed.

- Compute cryptographic digests for artifacts and use digests for immutable version references.
- Store metadata linking commit, repository, workflow, run ID, builder, dependencies, and build timestamp.
- Generate provenance or attestations using verifiable mechanisms; protect signing identities and keys.
- Sign artifacts or attestations with securely managed keys; restrict which users or workloads can sign.
- Store artifacts in registries with write access controls, auditability, and retention policies.
- Never overwrite published release tags; tags are merely labels, whereas digests identify content.
- Promote the exact verified artifact across environments rather than rebuilding separately for production.
- At deployment, verify signature, digest, build origin, workflow, and provenance policies before permitting rollout.

A signature only proves data was signed by a given key and has remained unchanged since signing. It does not prove source code is safe or the builder is trustworthy. Thus, verification policies must validate signer identity, source repository, authorized workflow, commit, build environment, and gate results.

### 4.7. Security Gates

A security gate is a decision point with explicit conditions. Every gate must define inputs, policies, pass thresholds, owners, and evidence.

Common gates include:

| Gate | Checks Performed | Example Blocking Conditions |
|---|---|---|
| Source review | Branch, approvers, workflow changes | Missing required review or branch policy violation |
| Secret scanning | Secrets in changes or scanned history | Unresolved exposed credential detected |
| SAST | Security flaw patterns in source code | Critical bugs exceeding defined thresholds |
| Dependency scanning | Vulnerabilities and package policies | Prohibited dependency or risk above threshold |
| IaC / container scanning | Cloud configs, images, and permissions | Publicly exposed config or critical image vulnerability |
| Testing | Unit, integration, security tests | Mandatory tests fail |
| Artifact policy | Digest, signature, provenance, SBOM | Missing evidence or unapproved build origin |
| Deploy policy | Approvals, environment, identity | Insufficient approvals or invalid artifact |

Set thresholds based on risk and remediation capacity. Avoid generating excessive unowned alerts because they erode trust in gates. For exceptions, require justification, scope, approver, compensating controls, and expiration date. Exceptions must be auditable and auto-expire rather than turning into permanent bypasses.

## 5. Verifying Controls Through Testing and Evidence

After implementing controls, prove they block the modeled attack paths. There are three levels of evidence:

1. **Configuration evidence:** policies, job permissions, branch protection, runner configs, and registry settings.
2. **Operational evidence:** job logs, scan results, audit events, signatures, and attestations.
3. **Test evidence:** test scenarios demonstrating behaviors are blocked or detected as expected.

Correct configuration is necessary but insufficient. For example, declaring read-only permissions does not prove the effective token lacks write access if permissions are inherited from a higher level.

### 5.1. Building a Risk – Control – Evidence Traceability Matrix

| Risk | Control | How to Test | Passing Evidence |
|---|---|---|---|
| Untrusted pull request steals secrets | Separate workflows, no secrets in untrusted contexts | Open test fork pull request and inspect job permissions | Job receives no secrets; access denied |
| Job holds excess permissions | Least privilege and short-lived tokens | Inspect token permissions in job and attempt out-of-scope action | Action denied; permissions logged |
| Runner retains cross-job data | Ephemeral runners, wipe workspace and caches | Run job checking for artifacts left by prior job | Next job cannot read old data |
| Dependency altered | Lockfiles, checksums, approved registries | Alter version or checksum in test environment | Build fails or policy alert triggers |
| Artifact substituted | Immutable digests and signature verification | Flip one byte or use another digest pre-deploy | Verification step rejects artifact |
| Unapproved deployment | Environment gates and auditing | Attempt deploy without required approver | Deployment blocked and event logged |

Run every test in a safe test environment using dummy data and restricted permissions. Never run destructive tests in production or use real secrets to demonstrate leaks.

### 5.2. Negative Testing

A secure pipeline must deny invalid actions. Actively test failure cases:

- Workflow modified without mandatory review.
- Test job attempting to access the release registry.
- Fork pull request attempting to invoke a step requiring secrets.
- Dependency absent from lockfile or coming from an out-of-policy registry.
- Artifact with mismatched digest.
- Attestation missing an authorized builder or repository.
- Signature created by an untrusted identity.
- Unauthorized user attempting to approve or deploy.
- Job attempting to reach network resources outside the allowlist.

Desired outcomes must be predefined: block the job, deny the token, block deployment, raise an alert, or open an incident. A check that merely logs while still permitting the dangerous action does not count as a blocking gate.

### 5.3. Example Least-Privilege Configuration

The following example illustrates a GitHub Actions-style check job. This is a reference snippet for reading and discussion; replace the action placeholder with an organization-verified commit SHA and adapt commands to the actual repository.

```yaml
name: verify-pull-request

on:
  pull_request:

permissions:
  contents: read

jobs:
  test:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<VERIFIED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false

      - name: Run tests
        run: ./scripts/test.sh
```

Points to verify:

- The workflow receives only repository contents read permissions.
- The action is pinned to a verified commit SHA instead of a mutable branch or tag reference.
- Checkout credentials are not persisted after fetching code.
- The test job receives no release secrets.
- The runner is isolated and shares no sensitive data with other jobs.

A separate release workflow may require workload identity permissions to acquire short-lived credentials. Grant that permission only in deploy or signing jobs that need it, constrain trust conditions on the cloud provider side, and require environment approvals before granting deployment rights. Never copy release permissions into routine test workflows.

### 5.4. Verifying Provenance Before Deployment

An artifact verification workflow can follow this sequence:

1. Retrieve the artifact digest from an approved registry or release manifest.
2. Download the attestation and verify its signature against the configured trust root.
3. Verify the signer or builder belongs to the trusted list.
4. Verify repository, commit, and workflow comply with release policy.
5. Verify the artifact digest inside the attestation matches the digest being deployed.
6. Verify gate results, SBOM, and required dependency policies.
7. Verify approvals, target environment, and deployment identity.
8. Record the decision, evidence, and deployed version identifier.

If any mandatory step fails, the process must reject deployment or route to an approved exception flow. Never bypass verification automatically just because a registry holds a tag named release or because a prior build succeeded.

## 6. Auditing Deployment Steps and Traceability

Pipeline security does not end when a build passes. Deployment directly affects live environments and therefore needs dedicated policies and evidence.

A deployment record should link:

- Person or system initiating the release request.
- Approvers and approval timestamps.
- Repository, commit, and workflow version.
- Builder identity and CI run ID.
- Artifact digest, signature, provenance, and SBOM.
- Security gate results and approved exceptions.
- Deployment identity, target environment, and execution outcome.
- Timestamp, status, correlation ID, and rollback actions if any.

Enforce appropriate separation of duties: code authors should not necessarily hold permission to self-approve and deploy their own changes. For high-risk systems, use per-environment approvals, dedicated deploy identities, and policies allowing only verified artifacts.

Logs must be queryable and protected against unauthorized modification. Synchronize clocks across systems, restrict log deletion rights, and define retention periods. Avoid printing secrets or sensitive data in logs. During incidents, operations teams must be able to trace backwards from any deployment to its artifact, build, workflow, commit, and reviewed change.

## 7. Iterative Learning and Implementation Process

Learning and adoption can be organized into six iterations. Each iteration produces an output consumed by the next.

| Iteration | Activities | Outputs to Retain |
|---|---|---|
| 1. Discovery | Map pipelines, assets, identities, and data flows | Architecture diagram and asset inventory |
| 2. Threat modeling | Identify actors, boundaries, entry points, scenarios, and priorities | Threat model with assumptions and owners |
| 3. Control design | Write requirements, select controls, and acceptance criteria | Risk – requirement – control matrix |
| 4. Implementation | Configure permissions, runners, dependencies, secrets, artifacts, and gates | Reviewed and version-controlled configs |
| 5. Verification | Run positive tests, negative tests, and collect evidence | Test results, logs, scans, signatures, and attestations |
| 6. Audit and improvement | Inspect deployments, exceptions, incidents, and risk changes | Release records and remediation plans |

Do not treat a threat model as one-and-done. Any major change to the CI platform, runners, registries, cloud providers, token issuance, or release processes can shift trust boundaries. Update the model and control matrix whenever architecture or assumptions change.

### 7.1. Completion Criteria for a Protection Iteration

An iteration is considered complete only when:

- Threat scenarios have clear scopes, conditions, and impacts.
- At least one security requirement maps to each risk being addressed.
- Controls have owners and are configured in the right components.
- Tests exist for both valid behaviors and behaviors that must be denied.
- Evidence is retained and linked to commits or configuration versions.
- Exceptions have approvers, justifications, expirations, and compensating controls.
- Deployment verifies the exact artifact that was built and checked.
- Detection, credential revocation, and rollback mechanisms exist when controls fail.

## 8. Common Mistakes

**Starting with tools instead of risks.** Installing multiple scanners will not fix a job holding registry write rights or a shared runner holding secrets. Identify attack paths first, then pick tools to enforce controls or produce evidence.

**Treating a green pipeline as proof of safety.** Passing status only indicates steps ran according to current logic. If the workflow lacks check steps, was altered, or checked the wrong artifact, a green result provides no assurance.

**Using one credential for the entire pipeline.** When one job is compromised, broad permissions turn a minor incident into release authority. Separate identities and permissions by task, environment, and lifetime.

**Trusting artifact tags.** Tags can be moved or overwritten. Use immutable digests and verify attestations on the deployment side.

**Scanning dependencies only at build time.** New vulnerabilities can be disclosed post-release. Maintain SBOMs and queryability over deployed artifacts to assess impact when new advisories appear.

**Treating log masking as sufficient secret protection.** Secrets can be encoded, split, exfiltrated over the network, or written to artifacts. Minimizing permissions and denying secrets to jobs that do not need them remain the primary defenses.

**Allowing indefinite exceptions.** Exceptions without expiration dates routinely become default configurations. Track owners and automatically require re-review upon expiration.

## 9. Self-Check List

Before putting a pipeline into use or making major changes, confirm:

- [ ] Flow from commit to deployment is mapped and trust boundaries are identified.
- [ ] Assets, identities, tokens, and secrets are inventoried.
- [ ] Threat actors, entry points, and scenarios are documented.
- [ ] Assumptions about pull requests, runners, caches, tokens, and registries are recorded.
- [ ] Workflows and sensitive configurations require mandatory reviews.
- [ ] Default job permissions are minimal; elevated permissions are granted only where needed.
- [ ] Untrusted jobs cannot access secrets or sensitive runners.
- [ ] Runners are isolated, updated, and wiped after runs.
- [ ] Dependencies are locked, source-verified, and scanned per policy.
- [ ] Secrets are narrowly scoped, short-lived, and backed by a revocation process.
- [ ] Artifacts have digests, origin metadata, and verifiable signatures or attestations.
- [ ] Security gates have thresholds, owners, and exception workflows.
- [ ] Deny cases have been tested, including mismatched artifact digests and unapproved deployments.
- [ ] Deployment verifies the exact tested artifact.
- [ ] Logs and audits link commits, builds, artifacts, approvals, and deployments.

## Conclusion

The CI/CD pipeline protection workflow starts with understanding the system and its trust boundaries, continues through threat modeling, and translates risks into requirements, controls, and tests. Protection quality is demonstrated by the ability to block over-privileged actions, detect unauthorized edits, verify artifact origins, and trace deployment decisions. When every control ties back to a threat scenario and produces verifiable evidence, the pipeline becomes an explainable, auditable, and continuously improvable delivery chain.
