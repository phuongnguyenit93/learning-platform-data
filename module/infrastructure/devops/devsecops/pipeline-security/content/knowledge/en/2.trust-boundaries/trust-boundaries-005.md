# Unprivileged Jobs vs. Jobs Permitted to Publish or Deploy

In `DEVSECOPS_PIPELINE_SECURITY`, a pipeline typically includes both code-checking jobs and jobs that deliver software externally. These two types of jobs process data of different trust levels and require very different permissions. Check jobs may have to run code supplied by a pull request; publish or deploy jobs hold permissions to write packages, release versions, or modify production systems. If the same execution domain or the same set of credentials serves both purposes, untrusted code can find ways to exercise release privileges.

Secure design divides the pipeline into privilege domains: **unprivileged jobs** perform work that may contact untrusted inputs using minimal permissions; **privileged jobs** perform publish or deploy actions only after verifying conditions, provenance, and check results. This separation must be reflected in identities, tokens, secrets, runners, artifact flows, and approval policies—not merely in job names.

## 1. Distinguishing the Two Job Groups

| Characteristic | Unprivileged jobs | Jobs permitted to publish or deploy |
|---|---|---|
| Purpose | Checkout, build, test, lint, code analysis, dependency scanning, and producing candidate artifacts. | Pushing packages/images, signing or releasing builds, creating releases, updating environments, or deploying to production. |
| Typical inputs | Pull requests, unreviewed commits, build scripts, dependencies, and configurations controlled by development branches. | Artifacts identified by digest, check results, provenance, commit metadata, and approval decisions. |
| Required permissions | Usually only repository read access and writing results to temporary per-run storage. | Only write access to designated registries/packages or deploy access to assigned applications, accounts, and environments. |
| Secrets and credentials | Receive no release secrets, production credentials, or broad write tokens. | Receive short-lived, purpose-scoped credentials only for the duration of the privileged action. |
| Execution location | Isolated runners dedicated to untrusted code, with no access to sensitive internal networks. | Dedicated runners or tightly managed execution pools with restricted reachability to deployment targets. |
| Execution conditions | Can run on pull requests or development branches per check policy. | Run only from accepted sources satisfying security gates and environment conditions. |

Not every build job is completely unprivileged. Some workflows must write caches or pull dependencies from private registries. In such cases, enumerate the exact auxiliary permissions needed, bound their scope, and ensure those credentials do not unlock release privileges. Similarly, publish and deploy jobs can be two separate steps: permission to push a package does not automatically include permission to modify production.

## 2. Why Permissions Must Be Separated

Code in a pull request can alter build scripts, tests, plugins, dependencies, or workflow definitions themselves. When a runner executes those contents, it can run arbitrary commands within the scope visible to the job. If the job holds a repository write token, release signing secret, or cloud credential, a malicious change can read or exercise those permissions.

Several configuration patterns commonly create privilege escalation paths:

- Issuing a write-capable token for the entire workflow when only one job needs that permission.
- Placing secrets in shared environment variables readable by every step or every job.
- Running pull requests from forks on runners connected to internal networks or shared with deploy jobs.
- Allowing a privileged job to re-checkout an unreviewed branch or commit and execute scripts inside it.
- Accepting artifacts from an untrusted job without verifying build origin, digest, and contents prior to release.
- Sharing caches, workspaces, or directories across both low-trust and release jobs.
- Trusting a branch name, workflow name, or an output provided by an earlier job without verifying conditions on the privileged job's side.

A key principle is that permissions must be granted right where they are needed, and data must be verified when crossing boundaries. Relationships such as `needs`, `depends_on`, or execution order only describe task dependencies; by themselves they do not prove an artifact is safe and do not confer integrity on output data.

## 3. Designing Boundaries Between Jobs

A pipeline can be divided into three layers. The verification layer processes untrusted code and inputs. The authorization layer decides whether a build qualifies for release. The privileged action layer publishes or deploys the exact accepted artifact.

```mermaid
flowchart LR
    Source[Pull request / commit] --> Verify[Unprivileged job<br/>Build, test, scan]
    Verify -->|Candidate artifact + metadata| Store[(Artifact store)]
    Verify --> Gate[Security gate<br/>Inspect results]
    Store --> Check[Authorization job<br/>Verify digest and provenance]
    Gate --> Check
    Check -->|Meets policy| Approval[Approval / environment condition]
    Approval --> Publish[Publish job<br/>Registry write permission]
    Publish -->|Immutable artifact| Release[(Registry / release store)]
    Release --> Deploy[Deploy job<br/>Per-environment identity]
    Deploy --> Target[Target system]
    Verify -.-> Audit[Logs and evidence]
    Check -.-> Audit
    Publish -.-> Audit
    Deploy -.-> Audit
```

These layers can be implemented as jobs, workflows, or separate systems depending on platform capabilities. Regardless of implementation, maintain the following properties:

1. **Untrusted inputs must not receive release permissions.** Jobs processing pull requests hold no signing secrets, package write tokens, or deployment credentials.
2. **Outputs are handed off as identified data.** Artifacts are stored by run ID and digest; subsequent jobs pull that exact object instead of selecting a mutable tag.
3. **Privileged jobs verify conditions themselves.** They check event source, repository, commit, ref, gate status, artifact, and environment immediately before using credentials.
4. **Execution environments are separated.** Untrusted jobs and privileged jobs do not share workspaces, credentials, or runner hosts carrying state from previous runs.
5. **Each permission has its own scope.** Code read, artifact write, package publish, and production deploy permissions are granted independently, revocable, and appropriately time-bounded.

### Verification and Candidate Artifact Creation Jobs

An unprivileged job may run on any pull request requiring checks. It should use a read-only token, receive no release secrets, and run on an isolated runner. If results or artifacts must be uploaded to storage, grant write access only to a temporary staging area dedicated to that run. Temporary write access must not allow replacing official packages or modifying published releases.

Treat source code, scripts, dependencies, logs, test results, and artifacts produced by this job as data susceptible to manipulation. A passing test does not by itself prove code is safe; a file named `release.zip` likewise does not prove it came from an approved commit. The job should record essential metadata such as repository, commit, ref, workflow, run ID, tool versions, and artifact digest.

### Release Eligibility Authorization Jobs

The authorization job checks conditions before permitting privileged actions. It must verify that the artifact came from the expected repository and run, the commit belongs to an allowed ref, required checks completed, and provenance complies with policy. If the platform provides attestations or signatures, verify the signature and required identity/origin attributes; the mere existence of an attestation file is insufficient to accept it.

Do not execute untrusted scripts, binaries, or hooks extracted from candidate artifacts inside a privileged authorization job. When inspecting contents is required, use appropriate parsers in an isolated environment, enforce size and file-type limits, avoid unsafe path extraction, and prevent inspected data from controlling shell commands. The authorization job should emit a structured decision bound to the digest and run ID so downstream jobs can re-verify it.

### Publish Jobs

The publish job holds write access only to the designated package or artifact repository. It takes the exact verified artifact, applies release tags under immutable rules if supported by the platform, and records the final digest. Do not let this job rebuild from the current branch when the goal is to release the exact tested version; rebuilding can produce different contents due to changed dependencies, tools, or environment state.

Publish credentials should be issued immediately before the write step and scoped strictly to the required namespace/package. When using platform tokens, declare write permissions on the publish job rather than at the workflow level. When using federated identities with cloud or registry providers, bind trust policies to the specific repository, workflow, ref, and environment; avoid trusting every workload in the organization.

### Deploy Jobs

The deploy job consumes the already-published digest and deploys that exact digest. It holds an environment-specific identity, such as separate roles or service accounts for staging and production. Permissions should be restricted to the necessary namespace, cluster, project, or resource group. A job does not need package publish permission if it only deploys, and a publish job does not need permission to alter production.

Before deployment, re-verify the artifact, signature/provenance, security policy, and environment approval. Record requester, approver, execution identity, digest, config version, and outcome. If deployment fails, the rollback process must also be permission-bounded and logged just like a normal deployment action.

## 4. Conditions for Transitioning from Unprivileged to Privileged Jobs

A boundary should not rely solely on whether the preceding job exited with code 0. A pipeline must define explicit acceptance conditions and verify them on the privileged job's side. Common conditions include:

| Condition | Verification question | Example control |
|---|---|---|
| Change origin | Did the commit come from an allowed repository, branch, or tag? | Accept only official repositories and protected release refs. |
| Review and approval | Did the change pass required review procedures? | Required reviewers, CODEOWNERS for workflows and release configs, environment approvals. |
| Security gates | Did mandatory checks satisfy policy? | Tests, SAST, dependency scans, secret scans, license/policy checks, and severity thresholds. |
| Artifact | Does the artifact match the accepted digest and run? | Pull by digest; match run ID, commit, and metadata; reject unidentified tags. |
| Provenance | Can it be proven which actor/task produced the artifact from which source? | Verify attestation/signature, builder identity, source revision, and workflow identity. |
| Target environment | Is the action targeting the authorized environment and requester? | Environment protection, dedicated roles, independent approvals, and deployment verification policies. |
| Privilege lifetime | Do credentials exist only for the duration needed? | Short-lived tokens, OIDC federation, post-job revocation, and no credentials stored in artifacts. |

Security gates need explicit policies for failed, unknown, or missing results. For instance, if a scanner fails or produces no report, a privileged job must not interpret that as "no findings." Exceptions may be allowed with justification, but exceptions must be bound to an approver, scope, expiration, and audit evidence.

## 5. Example Workflow Structure

The example below is conceptual YAML illustrating privilege boundaries; field names and syntax must be adapted to the actual CI/CD platform.

```yaml
jobs:
  verify:
    purpose: build-test-scan
    runner: isolated-untrusted
    permissions:
      repository: read
      temporary_artifact: write
    secrets: none
    outputs:
      candidate_digest: "digest of candidate artifact"
      source_revision: "checked-out commit"

  authorize:
    needs: [verify]
    runner: controlled-verification
    permissions:
      repository: read
      release_evidence: read
    checks:
      - protected_source_ref
      - required_security_gates_passed
      - artifact_digest_matches_run
      - provenance_identity_is_accepted
    result: signed_release_decision

  publish:
    needs: [authorize]
    condition: approved_release_decision
    environment: release
    runner: isolated-publisher
    permissions:
      package: write
    credentials: short_lived_publish_identity
    input: verified_artifact_digest

  deploy_production:
    needs: [publish]
    condition: production_approval_and_policy_passed
    environment: production
    runner: isolated-deployer
    permissions:
      target_environment: deploy_only
    credentials: short_lived_production_identity
    input: published_artifact_digest
```

In real configurations, do not blindly trust `outputs` values from a prior job. The authorize job should fetch metadata from verifiable sources and cross-check it against the current run. Publish/deploy jobs should also re-verify the digest and a decision signed or protected by an appropriate trust mechanism. If the platform does not support the permission fields illustrated, enforce equivalent boundaries using separate tokens, service accounts, runner policies, and registry/target permissions; never assume a conceptual config field creates a security boundary.

## 6. Anti-Patterns to Identify

### Using One Broad Write Token for All Jobs

A token issued at the workflow level may be usable by every job or step according to platform rules. If a test job executes untrusted code, the token can be exposed or abused. The fix is to place permissions per job, default to read-only, and grant write access only to jobs with corresponding duties. Check both platform-issued tokens and tokens stored in secret stores.

### Privileged Job Checking Out Pull Request Code

A workflow triggered after a check workflow finishes may run in a higher-privilege context. If that job checks out a commit controlled by the pull request and runs scripts from it, untrusted code enters a secret-bearing domain. Privileged jobs should consume artifacts by digest, inspect metadata, and check out code only from accepted refs when truly necessary; never run scripts from untrusted inputs inside credentialed environments.

### Relying Only on Tags or Artifact Names

Tags like `latest`, `stable`, or filenames can be overwritten, mispointed, or forged. Use immutable digests to identify contents, cross-check origin, and verify provenance. If a system only supports tags, implement overwrite protections and verify that the tag maps to an accepted digest at deployment time.

### Sharing Runners or Caches Across Trust Levels

An untrusted job can leave processes, files, credentials, or cache contents that affect a subsequent job. Prefer ephemeral runners, isolated workspaces, and caches partitioned by source/trust level. If hosts cannot be separated, prove state cleanup and privilege isolation before accepting privileged jobs.

### Approving Without Binding to the Artifact

An approver may have inspected one commit or version while the deploy job pulls a different artifact. Approval decisions must bind to commit, digest, environment, and change scope. Whenever any of these attributes change, the pipeline must require re-evaluation per policy.

## 7. Pipeline Review Checklist

- [ ] Do jobs processing pull requests and unreviewed code receive no release secrets or production credentials?
- [ ] Are tokens least-privilege and declared strictly on the jobs that need them?
- [ ] Are repository write, publish, and deploy permissions separated?
- [ ] Are runners, workspaces, caches, and credentials isolated by trust level?
- [ ] Are artifacts transferred by digest with metadata bound to repository, commit, and run ID?
- [ ] Do privileged jobs verify provenance, signatures, and security gate results before acting?
- [ ] Are privileged jobs prevented from executing untrusted scripts or binaries taken from pull requests or input artifacts?
- [ ] Are event source, ref, review, approval, and environment conditions checked immediately prior to granting privileges?
- [ ] Are privileged credentials short-lived, resource-scoped, and excluded from logs or artifacts?
- [ ] Do logs record permission grants, approvers, execution identities, digests, and publish/deploy outcomes?
- [ ] Do exception, rollback, and privilege revocation workflows have accountable owners and auditing?

When these conditions are met, the pipeline can process untrusted code with minimal privileges and then pass an artifact with clear identity and evidence to the release stage. Publish and deploy jobs receive only the necessary permissions at the moment of use, reducing the likelihood that a build-stage change turns into control over the target system.
