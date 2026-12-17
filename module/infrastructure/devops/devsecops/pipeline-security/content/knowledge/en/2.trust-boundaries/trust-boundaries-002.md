# Data Flow and Privilege Granting Flow Across Stages

Within the `DEVSECOPS_PIPELINE_SECURITY` module, securing a CI/CD pipeline means controlling the entire path from source code and workflow definitions through runners, dependencies, secrets, release artifacts, and deployment environments. Each stage both consumes data from the preceding stage and uses specific permissions to process that data. Therefore, it is necessary to track both **data flow** (what is introduced, produced, and forwarded) and **privilege granting flow** (who or which component is allowed to read, write, sign, or deploy).

A trust boundary appears whenever data or privilege crosses into a component with a different level of trust. A commit accepted into a protected branch may be a valid input for the release process, whereas the contents of a pull request from a fork remain untrusted data. A runner executing test code may read the repository, but that does not automatically mean the runner may read production secrets or hold release privileges. Likewise, an artifact uploaded to a registry is not implicitly authorized for deployment. A secure pipeline must prove input provenance, restrict permissions at each step, and verify conditions before crossing the next boundary.

## 1. Distinguishing Data Flow from Privilege Granting Flow

These two flows are closely related but answer different questions:

- **Data flow:** Where do source code, configuration files, parameters, dependencies, test results, logs, SBOMs, artifacts, and build evidence travel from and to? At which points can data be altered, forged, poisoned, or disclosed?
- **Privilege granting flow:** Which actor launches the pipeline? Which identity does the workflow receive? Which tokens or credentials are issued to the job? Which networks, filesystems, and services may the runner access? Who can write artifacts or deploy to an environment?

A pipeline can pass data correctly and still be insecure if an untrusted job has permission to read secrets. Conversely, permissions may be tightly constrained, yet input data remains dangerous if a dependency is substituted or an artifact is unverified. Design must examine both flows at the same boundary.

| Stage | Data passing through | Permissions commonly used | Control question |
|---|---|---|---|
| Events and source code | Commits, pull requests, tags, workflow configuration | Repository read permission; workflow trigger permission | Who generated the event and which code is allowed to trigger privileged jobs? |
| Workflow evaluation | YAML/workflows, expressions, parameters, cross-job outputs | Pipeline control tokens and workflow-declared permissions | Who can edit the workflow and can input data control commands or expressions? |
| Runner | Source checkout, scripts, caches, logs, and temporary files | Execution, filesystem, network, and job token permissions | Can running code affect other jobs or runners? |
| Dependencies | Lockfiles, packages, actions/plugins, base images | Registry download and read permissions; sometimes cache write permissions | Are dependencies version-pinned and source-verified? |
| Secrets and identities | Secret references, short-lived tokens, identity claims | Permission to read secrets or exchange identity for credentials | Which jobs truly need credentials, for how long, and for which resources? |
| Build and testing | Binaries, images, test results, SBOMs, logs | Permission to create files and write results | Are outputs bound to the exact commit, workflow, and checked dependencies? |
| Artifact storage and signing | Artifacts, digests, signatures, attestations | Registry read/write permissions and signing permissions | Who can replace artifacts or generate provenance evidence? |
| Deployment | Selected artifact, environment configuration, deployment state | Approval permissions and deployment permissions | Are the exact digest, provenance, and approval verified before deployment? |

## 2. End-to-End Flow Model

Data flow typically starts from a repository event, passes through verification and build steps, and produces an immutable artifact to move to the deployment environment. Privilege flow starts from the identity of the triggering actor or system, is translated by the workflow into per-job permissions, and may then be exchanged for a narrowly scoped service identity when accessing a registry or target environment.

```mermaid
flowchart LR
    A[Commit / Pull request / Tag] --> B[Workflow evaluation]
    B --> C[Isolated runner]
    C --> D[Locked dependencies]
    D --> E[Build and test]
    E --> F[Artifact and SBOM]
    F --> G[Immutable registry]
    G --> H[Provenance verification]
    H --> I[Environment approval]
    I --> J[Deployment]
    K[Actor identity] -.-> B
    L[Per-job least privilege] -.-> C
    M[Short-lived publish identity] -.-> G
    N[Dedicated deploy identity] -.-> J
```

Solid arrows represent the primary path of data and artifacts. Dashed arrows represent permissions or identities granted to a stage. A single broad-privilege token should not be reused across all steps: as the pipeline transitions between stages, permissions must be re-evaluated for the new task.

For example, a test job only needs to read code and run tests. A publish job needs additional write permission to the registry, but only after required checks succeed. A deploy job needs to read the published artifact and have permission to act on a specific environment. Separating these permissions prevents a compromised test script from arbitrarily releasing or deploying versions.

## 3. Boundaries at Source Code and Workflow Definitions

Source code and workflows are the starting point of the trust chain. A pipeline must distinguish at least the following event types:

- Pull requests from controlled internal branches.
- Pull requests from forks or external sources.
- Commits merged into a protected branch.
- Tags or releases created through a release process.
- Workflows invoked by another workflow or by an automated actor.

These events do not share the same trust level. Pull request contents can modify build scripts, tests, configuration files, or the workflow itself. If a workflow runs externally contributed code while simultaneously having access to secrets or a write-capable token, the contributor can cause the job to misuse those permissions in unintended ways.

Key controls include:

1. Protect release branches with required reviews, status checks, and rules governing users with merge rights.
2. Control changes to workflows, build scripts, and deployment configurations; require responsible reviewers to inspect sensitive changes.
3. Classify events and separate jobs handling untrusted code from jobs with secrets or write permissions.
4. Issue repository tokens with minimal scope, such as content read-only when a job only needs to check out and test.
5. Validate event-supplied data before passing it into shell commands, workflow expressions, branch names, file paths, or queries.

Do not concatenate user- or pull-request-supplied values directly into shell commands. Pass data via environment variables or validated inputs, use argument-separated command invocations, and validate formats against allowed values. Escaping a string does not replace semantic validation: a value may not break shell syntax yet still point to the wrong resource or alter a release selection.

External reusable actions, plugins, or workflows are also inputs into the trust chain. Pin them to immutable commits or reviewed versions, inspect the permissions they request, and update them through a controlled process. A version tag can change over time; a full commit reference identifies the exact code executed.

## 4. Boundaries at Runners and Execution Environments

The runner turns input data into active execution. From the moment source code, scripts, and dependencies run, they can read files, access environment variables, open network connections, and affect other processes within the runner's scope. Runners are therefore an especially critical boundary.

Prefer ephemeral runners created for a single job or a group of jobs at the same trust level and destroyed upon completion. If long-lived runners must be used, restrict who can dispatch jobs to them, isolate execution accounts, keep the operating system and tools patched, clean workspaces/caches appropriately after each run, and monitor for anomalous changes. Runners serving external pull requests should not share environments containing credentials or sensitive data with release jobs.

Controls must consider all four dimensions:

- **Identity:** Which account the job runs under, which tokens are attached to the process, and whether child processes can inherit them.
- **Filesystem:** Which workspaces, temporary directories, sockets, tool credentials, and caches can be read or written.
- **Network:** Which registries, metadata services, internal APIs, or deployment endpoints the runner can reach.
- **Persistence:** Whether data left behind after a job can be used or read by a subsequent job.

Caches are a data channel across multiple runs. If an untrusted job can write to a cache that a trusted release job later reads, cache contents can become a poisoned input. Partition caches by repository, branch, or trust level; avoid sharing writable caches between fork jobs and release jobs. For sensitive data or high-assurance outputs, verify checksums or rebuild from locked inputs rather than trusting a cache solely because the key name matches.

Runners should also have network permissions tailored to their task. Test jobs generally do not need access to management networks or production endpoints. If dependencies must be downloaded, allow connections only to approved registries or use a controlled proxy. Restricting egress reduces the ability of compromised code to exfiltrate data or fetch additional tools during the build.

## 5. Boundaries at Dependencies and the Software Supply Chain

Dependencies include libraries, packages, base images, compilers, actions/plugins, and build tools. They are commonly downloaded or executed inside the pipeline, so a substituted dependency can alter build output even when application code does not change.

To preserve reproducibility and provenance verification:

- Maintain lockfiles and pin both direct and transitive dependency versions where the ecosystem supports it.
- Verify checksums or signatures of downloaded packages; prefer internal registries or approved sources.
- Scan for vulnerabilities and license policies based on risk severity, and define time-bound exception handling.
- Generate an SBOM to record the components included in the artifact; link the SBOM to the corresponding artifact digest.
- Pin base images and build tools by immutable reference whenever possible.
- Track dependency changes via review and controlled updates, avoiding unbounded automatic upgrades in release jobs.

A scan result showing no known vulnerabilities only reflects the database and point in time of the scan. It does not prove that a dependency came from a trusted source or has not been modified. Vulnerability checks must therefore be combined with source verification, integrity checks, and usage allowlist policies.

## 6. Boundaries at Secrets and Service Identities

Secrets can be API keys, registry passwords, certificates, cloud tokens, or environment credentials. Once a secret is injected into a job, any code able to read environment variables, files, or associated processes can expose it. Masking values in logs only reduces direct display risk; it does not stop malicious code from sending secrets over the network, encoding them before printing, or writing them into artifacts.

Design secret access around these principles:

1. Only jobs that require a secret may request that secret.
2. Secrets are issued only within protected contexts, such as trusted branches or approved environments.
3. Credentials have short lifetimes, explicit audiences, and narrow resource scopes.
4. Never pass secrets via cross-job outputs, command-line arguments, artifacts, caches, or logs.
5. Revoke or rotate credentials upon suspected exposure; log secret access and usage.

Where supported by the platform, prefer short-lived workload identities via federated identity mechanisms such as OIDC over long-lived static cloud keys stored in the CI system. The service provider must verify claims such as repository, branch or tag, workflow, environment, and audience before issuing credentials. Enable identity token issuance only for jobs that genuinely need it. A job allowed to request a token must still be constrained to the exact target role and resources.

The per-job permission separation example below illustrates a workflow supporting per-job permission declarations; syntax and permission names must be adapted to the CI/CD platform in use:

```yaml
jobs:
  verify:
    permissions:
      repository-content: read
    steps:
      - name: Checkout source
        run: checkout-source
      - name: Run tests
        run: run-tests

  publish:
    needs: verify
    if: trusted_release_event
    permissions:
      repository-content: read
      workload-identity: request
    steps:
      - name: Obtain short-lived registry identity
        run: exchange-workload-identity
      - name: Publish verified artifact
        run: publish-artifact
```

The permission names in this example are conceptual labels, not a schema to be copied verbatim for a specific vendor. The intended takeaway is that the test job only reads source; the publish job only runs on a trusted release event and acquires workload identity permission only when needed to write to the registry. If the publish job does not need to modify the repository, do not grant it repository write permission.

## 7. Boundaries at Build, Artifacts, and Provenance Evidence

The build converts source code and dependencies into a deployable output. The output may be a binary package, container image, frontend bundle, chart, manifest, or installer. Outputs must be bound to the identity of the build run that produced them.

At a minimum, the system should record and make traceable:

- The exact source commit or revision.
- The workflow version and build definition executed.
- The job/runner identity or build environment.
- Critical dependencies and tools, referencing lockfiles and SBOMs where available.
- Required check results and approved exceptions.
- The digest of the produced artifact.
- The identity that wrote the artifact and signing/attestation evidence if present.

A digest uniquely identifies artifact contents. If two environments receive the same digest, they refer to the same content under the hash algorithm used. However, a digest by itself does not prove who built the artifact or whether it is safe. Provenance/attestation evidence must link the digest to the source, workflow, build run, and creating identity; signatures detect tampering with evidence and identify the signer.

The registry should support separate read and write permissions, store artifacts immutably or with version controls, and log operations. A build job may be granted write permission to the storage area designated for that run's artifacts. Permissions to delete, overwrite release tags, or alter registry settings should belong to separately controlled administrative roles.

Do not rebuild separately for each environment if the goal is to deploy the exact same verified build. Instead, build once, verify and store the artifact by digest, and promote that exact digest through staging and production. If environment-specific configuration is packaged separately, clearly record which configuration parts change and protect them with an appropriate process.

## 8. Boundaries at Security Gates and Deployment

A security gate is a condition that data or privilege must satisfy to proceed. Gates may evaluate tests, code quality, secret scanning, dependency scanning, container scanning, SBOMs, signatures, provenance, artifact policies, and environment approvals. A useful gate must have deterministic criteria, auditable results, and clear exception handling.

Before deploying, the system should verify at a minimum:

1. Does the selected artifact match the digest produced by a trusted pipeline?
2. Does the provenance evidence carry a valid signature and point to the authorized repository, revision, workflow, and build run?
3. Have required security gates passed and are any exceptions still valid?
4. Is the artifact within the release scope for the target environment?
5. Does the approver or approval process have authority for that environment?

Deployment permissions should be granted to a dedicated job or service, scoped per environment, and valid only for the needed duration. Test jobs, documentation jobs, or pull request jobs should not inherit production permissions. For sensitive environments, require independent approvals and restrict who can approve or modify protection rules. Deployment accounts should only have permission to update the specific application, namespace, project, or resource group needed.

A gate workflow can be represented as follows:

```mermaid
flowchart TD
    A[Artifact by digest] --> B{Valid provenance?}
    B -- No --> X[Reject and record]
    B -- Yes --> C{Security gates passed?}
    C -- No --> X
    C -- Yes --> D{Environment approved?}
    D -- No --> W[Await approval]
    W --> D
    D -- Yes --> E[Obtain scoped deploy identity]
    E --> F[Deploy exact digest]
    F --> G[Post-deploy check and audit log]
```

Gates must fail closed for mandatory conditions: if digest, signature, or approval authority cannot be verified, the pipeline must not treat the check as passing. Emergency exceptions require an accountable owner, justification, scope, expiration, and an audit trail for post-event review. Do not allow an arbitrary workflow variable to bypass all gates without independent control.

## 9. Auditing and Traceability

Pipeline logs must answer who launched a build, which code was used, which workflow ran, which dependencies were loaded, which permissions each job received, which artifact was produced, and who deployed it. To achieve this, records must be correlated using run ID, commit, digest, and service identity.

Audit records should include trigger events, initiating human or automated identity, approved workflow changes, per-job token permissions, metadata-level secret accesses, gate outcomes, artifact digests, signing evidence, approval decisions, and deployment outcomes. Logs must be protected from modification or deletion by the very job being audited; for critical systems, ship logs to centralized storage with separate access controls.

Do not log secret values or include them in audit data. Record only necessary metadata such as secret reference name, accessing identity, timestamp, and outcome. Synchronize clocks, retain logs per operational and security requirements, and restrict log read access because logs may still contain source fragments, internal paths, or sensitive operational details.

## 10. Illustrative Scenario: Pull Request and Production Release

Suppose a development team receives a pull request from a fork, later merges the change into the main branch, and creates a release.

**When the pull request is opened:** the workflow runs linting, unit tests, and code analysis on an ephemeral runner. The job receives only necessary read permissions. It cannot read release secrets, has no write access to the release registry, and has no deployment permissions. Caches are separated from the release stream. All values from the pull request are validated before being passed to commands or expressions.

**After the change is reviewed and merged:** a trusted workflow re-runs required steps on the merged revision. Dependencies are pulled from the lockfile and approved sources. The build produces the artifact, SBOM, and provenance linked to the commit and workflow definition. The publish job uses a short-lived workload identity to write the artifact to the registry. Signing or publishing permissions are restricted by repository and valid release events.

**When deploying to production:** the system fetches the artifact by its published digest. Verification checks signatures, provenance, gate results, and environment policies. After approval, the deploy job receives a dedicated identity with permission to update only the designated production resources. The deployment outcome and actual digest are recorded in the audit log.

If a dependency is later found to be compromised post-release, the team can trace from the digest back to the SBOM, build run, commit, workflow, and writing identity. This traceability identifies affected releases and supports evidence-based remediation.

## 11. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Using one broad-privilege token for all jobs | A test job can write code, publish, or deploy | Grant per-job permissions, expanding only at steps that require them |
| External pull requests can access secrets | Untrusted code can exfiltrate credentials | Separate secret-free workflows/jobs and use isolated runners |
| Runners reuse workspaces or caches across trust levels | Malicious code or stale data can persist into subsequent runs | Use ephemeral runners, partition caches, and clean data |
| Dependencies are fetched by mutable tags | The same workflow can receive different code across runs | Lock versions, verify checksums/signatures, and manage sources |
| Trusting only artifact tags or image names | Tags can be overwritten to point to different content | Deploy by digest and verify provenance |
| Rebuilding artifacts when promoting to production | Production artifacts may differ from tested artifacts | Promote the same digest across environments |
| Relying solely on log secret masking | Malicious code can still exfiltrate secrets externally | Reduce access, use short-lived credentials, and control network egress |
| Allowing gate bypass via arbitrary workflow variables | Protective conditions can be disabled | Manage exceptions independently with accountable owners and auditing |

## 12. Data Flow and Privilege Review Checklist

When evaluating a pipeline, walk the path from source to deployment and answer these questions:

- [ ] Are trigger events classified by trust level with external pull request flows separated?
- [ ] Are changes to workflows, build scripts, and deployment configs properly reviewed?
- [ ] Does each job receive only the read/write permissions and tokens required for its task?
- [ ] Are runners isolated, cleaned, and network-restricted?
- [ ] Are caches prevented from being shared between untrusted jobs and release jobs?
- [ ] Are dependencies, actions, plugins, base images, and build tools pinned and source-verified?
- [ ] Do secrets appear only in authorized jobs and environments with narrow lifetime and scope?
- [ ] Do artifacts have digests, SBOMs, and provenance bound to the exact revision and build run?
- [ ] Does the registry separate write, read, and delete permissions and audit artifact changes?
- [ ] Do security gates have clear criteria, controlled exception handling, and fail-closed behavior?
- [ ] Does deployment verify digest/provenance, require appropriate approvals, and use a dedicated identity?
- [ ] Do logs provide full traceability without exposing secrets or sensitive data?

A trust boundary is meaningful only when both the data crossing it and the permissions granted across it are controlled. When each stage has defined inputs, a distinct identity, least privilege, verifiable outputs, and an audit trail, the pipeline can prove why an artifact was permitted to travel from source code to the deployment environment.
