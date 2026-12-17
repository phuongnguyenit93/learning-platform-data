# Confidentiality, Integrity, and Availability in the Execution Chain

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, a CI/CD pipeline is an execution chain with access to source code, workflow configurations, runners, dependencies, secrets, artifacts, and deployment environments. Each component can become an entry point for compromise or a point of disruption if not adequately protected. Therefore, pipeline security must simultaneously preserve three foundational properties: **Confidentiality, Integrity, and Availability**, commonly known together as the CIA triad.

These three properties apply across the entire path from a code change to an artifact entering production. A pipeline may scan for vulnerabilities thoroughly yet remain insecure if deployment tokens leak in logs, artifacts can be swapped after checks, or runner outages prevent teams from shipping urgent patches. A CIA assessment must therefore examine data, identities, permissions, transformation steps, and pipeline operational resilience.

## 1. The Three CIA Properties in a CI/CD Pipeline

| Property | Goal in the Execution Chain | Core Control Questions |
|---|---|---|
| Confidentiality | Only authorized identities and processes can read source code, secrets, build data, and environment info. | Who can read this data, via which runner or log, and for how long? |
| Integrity | Source code, pipeline configs, dependencies, build outputs, and deployment commands are not modified without authorization. | How do we prove the released artifact was produced from the exact approved source and process? |
| Availability | Pipelines, runners, registries, and dependent services can perform required work within target response times. | When a runner, registry, or external service fails, how does the pipeline recover? |

The CIA properties are interdependent. For instance, a hijacked runner can expose secrets (loss of confidentiality), modify artifacts (loss of integrity), and wipe workspaces or exhaust resources (loss of availability). Effective controls must limit cascading impacts across properties rather than treating a single symptom in isolation.

## 2. Identifying Assets and Trust Boundaries

Before choosing tools, identify which data and components are being protected. In a typical pipeline, critical assets include:

- **Source code and workflow configurations:** application code, build scripts, pipeline definitions, policies, deployment configs, and approval rules.
- **Identities and credentials:** source control tokens, signing keys, registry access credentials, cloud permissions, and environment secrets.
- **Runners and workspaces:** machines or containers executing jobs, environment variables, temporary files, caches, logs, and leftover job data.
- **Dependencies and build tools:** packages, base images, actions/plugins, compilers, install scripts, and download sources.
- **Artifacts and build evidence:** binaries, container images, packages, SBOMs, signatures, provenance, check results, and approval records.
- **Deployment environments:** service accounts, clusters, servers, runtime configurations, and operational data.

Trust boundaries arise wherever data or permissions move from one control domain to another. Common boundaries include:

| Boundary | Typical Risks | Protection Requirements |
|---|---|---|
| Pull requests or fork code entering CI | Untrusted code attempts to read secrets or modify workflows. | Treat contributed code as untrusted input; restrict permissions and deny sensitive secrets to these jobs. |
| Workflows controlling runners | Workflow edits can request permissions beyond what the job needs. | Review workflow changes, enforce branch protection, and scope permissions per job. |
| Runners accessing secrets or cloud | Build processes can capture credentials and exfiltrate them. | Issue short-lived, narrowly scoped identities; isolate runners and control where secrets are used. |
| Dependencies entering the build environment | Substituted packages or actions can run arbitrary code. | Pin versions, verify sources and digests, scan dependencies, restrict download sources. |
| Artifacts entering registries | Artifacts are overwritten or swapped after verification. | Immutable storage, digest identification, artifact signing and verification. |
| Artifacts entering deployment environments | Unapproved artifacts or wrong sources can run in production. | Verify signatures, provenance, policies, and approvals prior to deployment. |

At each boundary, authenticate identities, check permissions, validate input data, and retain evidence. Never assume a job is trustworthy merely because it runs inside the CI system; trust must derive from the trigger origin, execution identity, granted permissions, and verification results.

## 3. Ensuring Confidentiality

Confidentiality protects data from unauthorized reading or disclosure. In a pipeline, secrets are vulnerable assets, though not the only ones. Private source code, internal configs, build logs, service names, environment details, unreleased artifacts, and test data can also leak valuable information.

### Common Leakage Paths

1. **Untrusted code running in jobs with secrets.** A pull request from a fork can alter build or test scripts to send environment variables over the network. Simply hiding secrets in the UI does not prevent running code from reading their values.
2. **Secrets appearing in logs or artifacts.** Debug commands, exceptions, environment dumps, configuration files, or test reports can record credentials. Log masking is only a helper layer and can miss encoded or transformed values.
3. **Overly broad or long-lived credentials.** Tokens shared across repositories, admin rights, or long-lived keys amplify damage when exposed.
4. **Runners reusing workspaces.** Subsequent jobs can read temporary files, caches, or credentials left behind by earlier jobs, especially when multiple trust levels share execution machines.
5. **Overly broad read permissions on artifacts and logs.** Users or jobs uninvolved in releases can still access private packages, logs holding internal details, or sensitive reports.

### Confidentiality Controls

- Never grant production secrets to jobs processing fork pull requests or untrusted sources. Separate jobs verifying contributed code from jobs needing release permissions.
- Use a secret manager or workload-identity credential issuance. Prefer short-lived, auto-expiring tokens scoped strictly to one repository, artifact, or environment.
- Separate permissions for reading code, writing artifacts, signing artifacts, and deploying. Normal build jobs do not need production deployment permissions; deploy jobs normally need only to read approved artifacts and update the specific target environment.
- Inject secrets only into the step that genuinely needs them, limit their lifetime in the process, and avoid printing environment variables or enabling debug output that could leak data.
- Use ephemeral runners or verifiably cleaned workspaces. Never share privileged runners between trusted and untrusted jobs.
- Scan for secrets in code history, new changes, logs, and artifacts. When a secret leak is detected, revoke or rotate the credential, determine access scope, and inspect usage logs.
- Restrict log and artifact read permissions by role. Enforce appropriate retention policies and strip sensitive data before publishing reports.

Log masking is no substitute for preventing malicious code from reading secrets. The primary measure is denying sensitive data to processes that do not need or are not sufficiently trusted to use it.

## 4. Ensuring Integrity

Integrity ensures that every input, transformation step, and output conforms to the approved process. In CI/CD, both **pipeline definitions** and **pipeline-generated products** must be protected. A successful build does not prove that source code, dependencies, runners, or artifacts are trustworthy.

### Points Where Results Can Be Altered

- **Source code and workflows:** unauthorized users modifying code, build scripts, run conditions, or check steps; workflows altered to bypass security gates.
- **Dependencies and tools:** package versions drifting along mutable tags, hijacked dependency publishing rights, or replaced third-party actions/plugins.
- **Runners and caches:** another process modifying workspace files, compromised runners tampering with build outputs, or caches holding stale or malicious data.
- **Artifacts:** packages or images overwritten in registries, wrong versions pulled, or checked artifacts differing from the artifact finally deployed.
- **Deployment process:** users bypassing approvals, modifying deployment parameters, or pipelines holding credentials broader than the job requires.

### Integrity Control Chain

**Protect source and workflows.** Use protected branches, mandatory reviews, independent approval rules, and minimal write permissions. Changes to workflow files, build scripts, policies, or release configs must be treated as software supply chain changes. Require appropriate owners to review sensitive files and retain change history.

**Lock and verify dependencies.** Use lockfiles, specific versions, and checksums or digests where supported by the ecosystem. For actions, plugins, and build images, prefer immutable references like commit SHAs or digests over mutable tags. Scan for vulnerabilities, check licenses, and generate SBOMs to document components included in the product. An SBOM describes components; it does not by itself prove an artifact has not been modified.

**Isolate build environments.** Use ephemeral runners, restrict network and OS privileges, and separate workspaces across jobs with different trust levels. Limit writable shared caches; when using caches, track creation sources, sharing scopes, and content verification methods. Highly privileged runners must be managed as critical infrastructure components.

**Identify artifacts by digest.** After building, record the artifact digest and store the artifact in a registry with write access controls, immutability policies, or overwrite-prevention versioning. Verification and deployment steps must reference the same digest. Never rely solely on tags like `latest` because tags can point to different content over time.

**Generate and verify provenance.** Provenance describes from which source, revision, workflow, and builder an artifact was created, along with relevant inputs. Signed attestations bind that evidence to the artifact. Before releasing, the system must verify the signature, builder identity, repository, revision, and accepted policies. Signatures are meaningful only when signing identities and trust rules are protected.

**Deploy the exact verified artifact.** Build once and promote the same artifact across environments. Do not rebuild separately for production after testing in staging, as the new build may pick up different dependencies or contents. Every deployment must check the corresponding digest, signature, provenance, security gates, and approvals.

## 5. Ensuring Availability

Availability ensures teams can test, build, and deploy when needed. An unavailable pipeline can delay security patches, leaving critical bugs exposed longer or disrupting release operations. The goal is not to eliminate all outages, but to reduce disruption likelihood, bound impact, and recover under control.

### Causes of Disruption

- Sudden spikes in job queues, runner capacity exhaustion, or resources monopolized by runaway jobs.
- Outages of external registries, package repositories, source control services, authentication systems, or cloud services.
- Misconfigured pipelines, retry loops generating heavy load, corrupted caches, or accidental deletion of needed artifacts.
- Malicious code or overprivileged users exhausting resources, deleting runners, deleting artifacts, or altering operational configs.
- A shared component becoming a single point of failure across multiple repositories or development teams.

### Availability Controls

- Monitor queue depth, runner wait times, job failure rates, build durations, registry access errors, and recovery times. Set alert thresholds tied to release impact.
- Allocate runners by trust level and priority. Cap concurrency, runtimes, and resources for untrusted jobs so an anomalous pull request cannot starve the entire system.
- Maintain standby runner capacity and replacement procedures when primary pools fail. Ephemeral runners must be reproducible from controlled configurations.
- Use mirrors or caches for common dependencies where appropriate, while still verifying versions and digests. Speed-enhancing caches must never become the sole source of truth or bypass integrity checks.
- Design timeouts, bounded retries, and backoff for transient errors. Retry only safely repeatable operations; avoid infinite retries or repeating non-idempotent deployment steps.
- Back up critical configurations, policies, release metadata, and retained artifacts. Regularly test restoration, including access permissions and backup integrity.
- Prepare a controlled emergency release procedure when a dependent CI service fails. Fallback processes must still verify sources, artifacts, approvals, and retain audit trails.

Define recovery objectives matching service criticality. RTO (Recovery Time Objective) specifies the maximum target time to recover; RPO (Recovery Point Objective) specifies acceptable data loss. Both metrics must be validated through drills, not merely documented.

## 6. Placing Security Gates Across the Execution Chain

A security gate is a check condition enforced before a pipeline moves to a higher-risk step. Gates should attach to specific assets and trust boundaries, produce machine-readable results, and retain evidence. Not every alert needs to block releases; organizations should predefine severities, acceptance thresholds, and exception approvers. Core conditions such as invalid identities, bad signatures, or mismatched artifact digests should follow a default-deny policy.

| Stage | Typical Gates and Controls | Evidence to Retain |
|---|---|---|
| Source change ingestion | Branch protection, reviews, workflow edit authorization checks, secret scanning. | Revision, reviewers, check results, and approval status. |
| Dependency verification | Verify lockfiles, package sources, digests, vulnerabilities, and licenses. | Dependency list, SBOM, scan reports, and approved exceptions. |
| Build | Isolated runner, least privilege, script checks, generate artifact and provenance. | Builder identity, workflow, revision, build parameters, and digest. |
| Registry push | Verify digest, sign artifact or attestation, enforce write permissions and retention policy. | Signature, provenance, storage location, and registry operation history. |
| Deployment | Verify artifact, policy, environment approval, and narrowly scoped deploy permissions. | Executing person or workload, digest, target environment, timestamp, and outcome. |
| Post-deployment operations | Monitor health, reconcile actual running version, and record rollback trails. | Running version, deployment events, alerts, and recovery history. |

A gate is useful only when it has an owner, pass/fail criteria, and a failure-handling workflow. When exceptions are allowed, document justification, scope, approver, and expiration; exceptions must not automatically become permanent configuration.

## 7. Example Least-Privilege Execution Flow

The conceptual configuration below illustrates separating contributed-code verification jobs, build jobs, and deployment jobs. This is conceptual YAML illustrating the design, not a configuration runnable directly on a specific CI platform; field names and permission mechanisms must be mapped to the target system in use.

```yaml
pipeline:
  pull_request:
    trust: untrusted
    permissions:
      source: read
      secrets: none
      production: none

  validate:
    runner: ephemeral-isolated
    permissions:
      source: read
      artifact: none
    steps:
      - secret-scan
      - static-analysis
      - dependency-audit
      - test

  build:
    trigger: protected-branch-after-review
    requires: validate
    source-trust: reviewed
    runner: ephemeral-isolated
    permissions:
      source: read
      artifact: write-release-candidate
      production: none
    outputs:
      artifact: immutable-digest
      provenance: signed-attestation

  deploy:
    requires:
      - security-policy-pass
      - environment-approval
    permissions:
      artifact: read
      target-environment: deploy
    inputs:
      artifact: previously-built-digest
    checks:
      - verify-signature
      - verify-provenance
      - verify-policy
    audit:
      - actor
      - source-revision
      - artifact-digest
      - target-environment
      - result
```

This flow enforces several clear constraints:

- Pull request jobs have no secrets or production permissions, because checked code may come from external contributors.
- The `validate` job only needs to read code and run checks; it has no artifact write or deployment permissions.
- The `build` job runs only from a protected branch after review, producing a release artifact with a digest and provenance, yet needs no production credentials.
- The `deploy` job only reads the generated artifact, verifies evidence, and requires target environment approval. It does not rebuild source code.
- Deployment logs record identity, revision, digest, environment, and outcome to support audits and incident investigations.

In real implementations, examine how the CI platform inherits permissions between workflows and jobs. If permissions are set at the workflow level, default them to the lowest level and elevate permissions only for the jobs that need them. Short-lived workload identities via OIDC or equivalents generally reduce the need to store long-lived cloud keys in the CI system.

## 8. Auditing Deployment Steps and Incident Investigation

Build logs alone cannot prove a release is valid. Deployment records must link **who or which workload** executed it, **which source code** was used, **which artifact** was released, **which evidence** was verified, **who approved**, **where it was deployed**, and **what happened**.

An audit record should contain at minimum:

- Pipeline run ID and executed workflow identifier.
- Initiating user identity, workload identity, source repository, and revision.
- Artifact digest, registry location, signature, provenance, and verification outcome.
- Security gate results, accepted exceptions, and approval details.
- Target environment, timestamp, before/after versions, and deployment or rollback status.

Records require restricted write permissions, appropriate retention periods, and queryability during investigations. Clock synchronization across systems enables event correlation. Never write raw secrets to audit logs; record identities or safely masked credential references instead. When issues arise, cross-reference revision, digest, and provenance to identify which artifacts were built and deployed, then revoke affected identities, isolate relevant runners or credentials, and re-release from verified sources.

## 9. CIA Protection Self-Check

The following questions can be used during pipeline reviews or periodic assessments:

1. Can jobs from pull requests or forks read secrets, repository write tokens, or production credentials?
2. Does each job receive only the permissions and identity required for its task?
3. Are runners isolated and cleaned or replaced after jobs? Do caches have clear sharing scopes and source verification?
4. Are workflows, build scripts, dependencies, and actions/plugins reviewed, version-pinned, and source-verified?
5. Do artifacts have immutable digests, signatures, and verifiable provenance?
6. Does the deployed artifact match the exact digest that passed checks and approvals?
7. Do security gates have clear pass/fail criteria, owners, and exception workflows?
8. Can you determine who or which workload deployed which revision and artifact into each environment?
9. If a runner, registry, or dependent service fails, does the pipeline have a tested recovery plan?
10. Do logs, artifacts, SBOMs, and deployment evidence have appropriate access controls and retention periods?

If any question cannot be answered, record the relevant asset and boundary, determine the impact on CIA, and prioritize risk-reduction measures by impact level. Securing a CI/CD pipeline works only when confidentiality, integrity, and availability controls are applied end to end from source code to deployment and backed by auditable evidence.
