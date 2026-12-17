# What CI/CD Pipeline Security Is and Why It Needs Dedicated Protection

A CI/CD pipeline automatically turns source code changes into tested, packaged, and deployed software. Because a pipeline can read private code, download dependencies, use authentication credentials, produce artifacts, and modify live environments, the pipeline itself is a critical part of the attack surface. An attacker who compromises a pipeline can tamper with test results, steal secrets, replace release packages, or deploy malicious code even when the application source code passes normal checks.

Within the scope of **DEVSECOPS_PIPELINE_SECURITY**, pipeline security covers the entire chain from source repositories and workflow definitions to runners, dependencies, secrets, release artifacts, and deployment operations. The goal is to establish clear trust boundaries, enforce least privilege, prove that artifacts are produced from authorized sources and processes, apply verifiable security gates, and maintain a complete audit trail for every release.

## 1. What Is a CI/CD Pipeline?

CI (Continuous Integration) automatically integrates source code changes and executes steps such as compiling, testing, code analysis, dependency checking, and packaging. CD (Continuous Delivery or Continuous Deployment) delivers verified outputs to staging or production environments. A pipeline is the set of workflows, jobs, steps, runners, service accounts, policies, and connections that a CI/CD system uses to execute that chain of work.

A typical pipeline may include:

1. Receiving an event from a push, pull request, tag, or release action.
2. Fetching source code and configuration at a specific revision.
3. Installing dependencies, compiling, and running tests.
4. Executing security and policy checks.
5. Producing artifacts, an SBOM, and build provenance metadata.
6. Pushing artifacts to a registry or release repository.
7. Verifying release conditions, obtaining a deployment identity, and deploying to the target environment.
8. Recording results, approvers, deployed versions, and rollback capability.

A pipeline is not just a YAML file. It also includes the permissions of the account running the workflow, the code of actions or plugins, the machines running jobs, caches, registries, secret stores, network routes, and permissions on target environments. Securing only one part—such as enabling vulnerability scanning for source code—leaves other attack paths open.

## 2. Why Does a Pipeline Need Dedicated Protection?

**Pipelines hold significant execution and access privileges.** Runners typically execute shell commands, build scripts, and tools provided by the project or dependencies. A job may be granted tokens to read repositories, write packages, create releases, or deploy. If untrusted code runs inside an overly privileged job, an attacker can abuse the legitimate permissions of the CI/CD system.

**Pipelines are the path from code changes to live environments.** A malicious change in a workflow, action, build script, or dependency can affect multiple releases. Automated deployment systems increase release velocity, but they can also automate the distribution of a tampered artifact.

**Inputs have different trust levels.** Pull requests from forks, new contributors, protected branches, third-party actions, packages from public registries, and internal artifacts cannot be treated as having the same trust level. If a pipeline does not distinguish between them, an untrusted input can reach secrets or deployment permissions.

**A single compromise can affect multiple systems.** Shared runners, long-lived credentials, or tokens scoped across multiple repositories create a large blast radius. An attacker can pivot from one job to registries, artifact stores, or other deployment environments.

For example, a pull request modifies a workflow to execute a script controlled by the submitter. If the workflow grants a repository write token and injects secrets into the job environment, the script can exfiltrate the token or secrets. With those permissions, an attacker can alter workflows, publish packages, or tamper with artifacts. Therefore, application security testing must be paired with controls over trigger events, job permissions, runners, identities, and the release process.

## 3. Identifying Trust Boundaries

A trust boundary is the point where data, code, or permissions cross from a component at one trust level to another. Every boundary crossing requires appropriate authentication controls, integrity verification, and privilege limits.

~~~mermaid
flowchart LR
    A["Developer / Pull request"] --> B["Source repository<br/>Branch and workflow policy"]
    B --> C["CI/CD control plane<br/>Event and job permissions"]
    C --> D["Isolated runner<br/>Build and test"]
    E["Dependency registry"] --> D
    D --> F["Artifact registry<br/>Digest and attestation"]
    F --> G["Release policy gate"]
    G --> H["Deployment identity"]
    H --> I["Environment<br/>Staging / Production"]
    C --> J["Audit log"]
    D --> J
    G --> J
    H --> J
~~~

Critical boundaries include:

- **Contributor to repository:** who is allowed to create branches, modify workflows, approve, and merge? Pull requests from forks may contain untrusted code or configurations.
- **Repository to control plane:** which events are allowed to trigger workflows? Which workflows are allowed to run on pull requests, tags, or releases?
- **Control plane to runner:** which tokens, secrets, OS privileges, and network access is a job granted? Could a previous job have left behind data or credentials on the runner?
- **Runner to dependency sources:** where do dependencies and actions come from, and do they have pinned versions and integrity checks?
- **Runner to artifact store:** do artifacts have immutable digests, restricted write permissions, and provenance metadata?
- **Release gate to target environment:** which actor or workload identity is permitted to deploy? Is the artifact verified to be the exact one that passed checks?

At each boundary, three questions must be answered: who or which system does the input come from; which permissions are allowed to cross; and what evidence confirms that the input or action is valid.

## 4. Components That Must Be Protected

| Component | Common Risks | Recommended Controls |
|---|---|---|
| Source repository and branches | Unauthorized changes to workflows or build scripts; merging unreviewed code | Branch protection, required reviews, CODEOWNERS for sensitive workflows and scripts, restricting bypass permissions |
| Events and workflows | Untrusted pull requests running in a context with secrets or write tokens | Separate untrusted code verification flows from release flows; per-job token permissions; review trigger conditions |
| Actions and plugins | Compromised or hijacked actions; reliance on mutable tags | Pin third-party actions to full commit SHAs, verify source and version, restrict allowed actions |
| Runners | Malicious jobs reading leftover data, stealing credentials, or accessing internal systems | Ephemeral runners or a clean environment per job, workload isolation, OS patching, network and system privilege restrictions |
| Dependencies | Spoofed packages, substituted versions, vulnerable dependencies | Lockfiles, checksums, trusted registries, dependency review, vulnerability scanning, and package source controls |
| Secrets and identities | Exposure of long-lived tokens, shared credentials, excessive privileges | Narrowly scoped secrets, short-lived credentials, OIDC or workload identity, rotation and revocation |
| Artifacts | Package replacement after build, inability to trace an artifact back to a commit | Immutable digests, separated read/write permissions, verified SBOMs, signatures, and provenance |
| Deployments | Deploying the wrong artifact or to the wrong environment; inability to identify the actor | Environment protection, approvals when needed, dedicated deployment identity, policy gates, and audit logs |

### 4.1. Protecting Source Repositories and Workflow Definitions

Workflows are executable code. Anyone who can modify a workflow can usually alter how tests run, how secrets are retrieved, where dependencies are downloaded from, or where artifacts are sent. Therefore, workflow files, build scripts, Dockerfiles, deployment manifests, and runner configurations must be treated as sensitive assets.

Apply branch protection to release branches; require independent reviews for changes to workflows and security configurations; and use CODEOWNERS to route sensitive changes to the responsible owners. Restrict administrative privileges and the ability to bypass protection rules. For release tags, control who can create, modify, or delete tags according to the platform's capabilities.

Clearly separate workflows that handle untrusted code from release workflows. Pull requests from forks generally should not receive secrets or write-scoped tokens. On GitHub Actions, exercise particular caution with the **pull_request_target** event: this event runs in the context of the target repository; if the workflow subsequently checks out and executes code from the pull request, untrusted code can run in a high-privilege environment. Do not run scripts or binaries from a pull request inside a job that holds secrets or privileged tokens.

Do not interpolate user-controlled data directly into shell commands. Pass data safely through validated inputs or environment variables, validate formats, and prevent that data from becoming part of the command syntax.

### 4.2. Isolating and Reducing Runner Privileges

The runner is where code is executed, so assume that any job running untrusted code can attempt to read files, processes, environment variables, and network connections accessible to that job.

- Prefer ephemeral runners: provision a runner for the job and destroy or rebuild it from a clean image after the job finishes.
- Do not share stateful runners between public pull requests and release jobs that hold secrets.
- For self-hosted runners, separate pools by trust level, repository, and environment; do not grant broad internal network access if jobs do not need it.
- Avoid running jobs as a privileged/admin account, enabling privileged mode, or mounting the Docker socket without an evaluated need.
- Clean workspaces, caches, and temporary data that may contain credentials; update runners and build tools regularly.
- Restrict outbound network access to only required registries, services, and endpoints when the architecture permits.

Long-lived shared runners increase the risk of residual data and lateral movement between jobs. If switching to ephemeral runners is not yet possible, separate runner pools, enforce verifiable cleanup, restrict OS privileges, and never run untrusted workloads on the same pool as release workloads.

### 4.3. Managing Dependencies and Actions

Every dependency or action downloaded into a pipeline can affect the build output. Lockfiles help pin package versions, but package sources and integrity still need verification. For third-party actions, pinning to a full commit SHA prevents a mutable tag such as v4 from being moved to point to different content. SHAs must be reviewed and intentionally updated when upgrading versions.

Use approved registries, verify checksums or signatures where the ecosystem supports them, review new dependencies, and scan for vulnerabilities according to policy. Dependency review can be used to detect new packages or risky versions directly in pull requests. Pinning versions does not replace security updates: teams still need a process to evaluate and upgrade pinned SHAs or versions.

### 4.4. Protecting Secrets and Identities

Secrets include access tokens, signing keys, passwords, certificates, and connection credentials for other systems. Do not embed secrets in repositories, images, artifacts, logs, or command-line arguments that may be recorded. Secret masking in logs is only a mitigation against accidental leaks; it does not stop malicious code from reading and exfiltrating a secret.

Apply these principles:

- Grant secrets only to jobs that genuinely need them, scoped to the exact repository and environment.
- Do not grant secrets to workflows executing code from forks or untrusted sources.
- Use short-lived credentials and workload identities whenever possible. OIDC federation lets CI/CD exchange an identity token for temporary permissions from a cloud provider or target service, avoiding long-lived cloud keys stored in repositories.
- Separate identities for reading source, writing artifacts, and deploying. Do not use a single omnipotent token across all jobs.
- Rotate and revoke credentials when exposure is suspected; inspect access logs on the systems that accept those credentials.

Permissions to mint OIDC tokens or request credentials are themselves sensitive. Grant them only to deployment jobs restricted by repository, branch, workflow, and environment; the token-receiving service must verify the appropriate claims before granting access.

## 5. Proving Build Provenance and Protecting Artifacts

A secure artifact requires evidence that answers: which artifact is being deployed; which repository and commit it came from; which workflow and builder produced it; which dependencies or input materials were involved; and whether the build process met policy.

**Build provenance** is metadata describing the origin and creation process of an artifact. Depending on the platform, provenance can be represented using SLSA provenance or an in-toto-compatible attestation. Useful provenance typically records:

- Source repository and revision, usually an immutable commit SHA.
- Builder and workflow identity, including the revision of the workflow definition.
- Build parameters and significant input materials, such as dependencies or base images.
- Digest of the output artifact.
- Identity and signature of the party generating the attestation.

Provenance must be bound to the artifact's digest. Recording only a filename or mutable tag gives the deployer no assurance that the exact content is being verified. The release system should sign attestations using a trusted builder identity and store artifacts together with their evidence in an access-controlled repository.

**SBOM (Software Bill of Materials)** lists the software components contained in a product, such as packages and versions. An SBOM supports inventory tracking and impact assessment when a vulnerability is disclosed in a dependency. SBOMs and provenance complement each other: an SBOM describes what the product contains; provenance describes how and from where the product was built.

Before deployment, a release gate should verify:

1. The signature or attestation is valid and created by a trusted builder identity.
2. The received digest matches the digest that was tested and approved.
3. The repository, commit, workflow, branch, or tag complies with release policy.
4. Provenance contains all required fields and does not reference an unapproved builder or source.
5. The SBOM and security check results meet the product's policy thresholds.

Build once and promote the exact same digest through staging and production. If each environment rebuilds separately, two artifacts can differ even with the same version name; staging test results then no longer prove anything about the content deployed to production. SLSA is a framework of practices and assurance levels for the software supply chain; generating provenance alone does not guarantee security if the builder identity, input sources, or verification step are untrustworthy.

## 6. Security Gates in the Pipeline

A security gate is a control point that decides whether a change, build, or deployment is allowed to proceed. A gate needs an owner, measurable criteria, failure behavior, and a clear exception process.

| Stage | Typical Checks | Conditions to Proceed |
|---|---|---|
| Pull request | Secret scanning, SAST, dependency review, workflow and policy checks | No blocking violations; sensitive changes have been reviewed |
| Build | Build configuration, dependency, container, IaC, and runner privilege checks | Build runs in an allowed environment; scan results meet thresholds |
| Packaging | Generate SBOM, digest, and provenance; sign artifact or attestation | Artifact and evidence are generated by a trusted builder |
| Release | Verify signature, provenance, source commit, vulnerabilities, and licenses against policy | Exact verified artifact; all mandatory requirements pass |
| Deploy | Environment approval, deployment identity, environment policy, and status checks | Actor, artifact, target, and timing are all authorized |

Not all findings carry the same severity. Teams should define risk-based blocking thresholds—for example, an exposed secret, an invalid signature, or a critical dependency vulnerability may require immediate blocking, whereas low-risk warnings may create a ticket to be resolved within a deadline. Rules must be consistent and explainable.

Exceptions require an approver, justification, scope, mitigating controls, and an expiration date. Do not turn bypass mechanisms into the default path. When an exception expires, the gate must re-evaluate and require remediation or a controlled renewal.

Gates must also be trustworthy. If a check job can be modified in the same pull request without review, or if check results can be replaced with fake artifacts, the gate only creates an illusion of security. Protect check workflows, bind results to the commit or digest, and separate artifact creation permissions from deployment approval permissions when risk requires it.

## 7. Example of Least-Privilege Separation

The following example illustrates separating code verification permissions from deployment permissions using GitHub Actions syntax. This is an illustrative configuration; replace action placeholders with reviewed full commit SHAs and adjust environment names for the actual repository.

~~~yaml
name: ci-and-release

on:
  pull_request:
  push:
    branches: [main]

# Default token only has read access to repository contents.
permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - name: Checkout source
        uses: actions/checkout@<reviewed-full-commit-SHA>
      - name: Run tests and security checks
        run: ./ci/verify.sh

  deploy:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: verify
    runs-on: ubuntu-latest
    environment: production
    permissions:
      contents: read
      id-token: write
    steps:
      - name: Obtain short-lived deployment identity
        run: ./ci/request-deployment-identity.sh
      - name: Verify artifact provenance and deploy
        run: ./ci/verify-and-deploy.sh
~~~

Key points to note:

- The verify job only needs to read source to run checks; it needs neither package write permissions nor deployment permissions.
- The deploy job only runs after verify succeeds and only on pushes to the designated release branch.
- The deploy job uses an environment where approvers, allowed branches, and protection rules can be configured.
- The **id-token: write** permission appears only on the job that needs to obtain a short-lived identity. The cloud or target service must still verify token claims before granting access.
- In production systems, download the exact built artifact and verify its digest and provenance before deploying. Do not let the deploy job pull a fresh artifact by a mutable tag.
- Workflows handling pull requests must not execute untrusted code in jobs holding secrets or deployment permissions. Separately review any use of pull_request_target and similar trigger mechanisms.

## 8. Auditing and Tracing Deployment Operations

During an incident, teams must determine which person or workload ran the workflow, which workflow revision was used, which artifact was built, and which digest reached an environment. Therefore, logs should record at minimum:

- Repository, commit, pull request, or tag that triggered the pipeline.
- Workflow revision, job, runner identity, and execution timestamps.
- Versions of critical actions, dependencies, and base images.
- Results of security gates, policy decisions, and approved exceptions.
- Artifact name, digest, signature, and provenance verification result.
- Deployment identity, approvers, environment, deployment target, and outcome.

Logs must be protected against tampering by the very job being audited. Logs can be shipped to a centralized system with dedicated write permissions, retention limits, and synchronized clocks. Do not write secrets or sensitive data to logs. Credential creation events, token usage, workflow modifications, permission changes, and production deployments should be correlatable to investigate an individual release.

Auditing is not only for compliance. It quickly answers operational questions: which version is running in which environment; which commit that artifact came from; who approved it; which gates were bypassed; and what must be revoked or rolled back if a compromise is detected.

## 9. Step-by-Step Implementation Approach

1. **Map the pipeline:** inventory repositories, workflows, runners, actions, registries, secrets, artifacts, and target environments. Document owners and data/privilege flows between them.
2. **Classify trust levels:** separate pull requests from forks, internal branches, release branches, deployment workflows, and runners by risk level.
3. **Reduce privileges:** set minimal token permissions at the workflow and job levels; separate build, publish, and deploy identities; replace long-lived credentials with short-lived ones wherever possible.
4. **Isolate execution environments:** prefer clean ephemeral runners per job; separate untrusted workloads from runners with internal access or secrets.
5. **Control inputs:** pin actions, lock dependencies, verify package sources, and protect workflow changes.
6. **Generate release evidence:** generate SBOMs, digests, and provenance; sign with the builder identity; store evidence alongside artifacts.
7. **Verify before deployment:** require release gates to check digest, signature, source commit, workflow, and policy; promote the same artifact across environments.
8. **Log and rehearse response:** verify end-to-end traceability of a deployment; rehearse revoking credentials, halting releases, invalidating artifacts, and rolling back.

When a pipeline compromise is suspected, pause or restrict related release flows, revoke potentially exposed credentials, preserve logs and artifacts for investigation, identify which digests were deployed, and rebuild from verified sources and builders. Recovery is complete only once identities, workflows, runners, and release paths have been cleaned or replaced.

## 10. Common Misconceptions

- **“A private repository means workflows are trustworthy.”** Private repositories can still receive untrusted dependencies, actions, or pull requests; access permissions and trust boundaries still require controls.
- **“Source code scanning makes the pipeline secure.”** Code scanning does not prevent workflow tampering, runner compromise, secret theft, or artifact replacement.
- **“Secrets are masked in logs, so they cannot leak.”** Code running in a job can read a secret and exfiltrate it over the network; log masking only mitigates one type of leak.
- **“Using a version tag is enough to pin an action.”** Tags can be moved; pinning to a full commit SHA with a reviewed update process identifies the exact action code.
- **“Rebuilding in production is safer.”** Rebuilding produces an artifact different from the one tested in staging. Promote the same digest and verify provenance before deploying.
- **“Having a signature means the artifact is safe.”** A signature only proves content was signed by a given identity. You must verify whether that identity is trusted, whether the source and workflow are allowed, and whether the artifact satisfies policy.

## 11. Baseline Checklist

- [ ] Workflows, build scripts, and deployment configurations are protected by reviews and branch policies.
- [ ] Untrusted pull requests do not receive secrets or write/deploy tokens.
- [ ] Token permissions are set to least privilege per job; OIDC permissions are granted only to jobs that need them.
- [ ] Actions and dependencies have pinned versions, verified sources, and an update process.
- [ ] Runners are isolated and cleaned or rebuilt; untrusted workloads do not share privileged runners.
- [ ] Secrets are scoped per job/environment with rotation and revocation mechanisms.
- [ ] Artifacts have immutable digests, SBOMs, and provenance; signatures and origins are verified before deployment.
- [ ] Security gates have blocking thresholds, owners, and time-bound exceptions.
- [ ] Production deployments have environment policies, dedicated identities, and audit logs.
- [ ] A running digest can be traced back to the commit, workflow, builder, approvers, and deployment event.

## Conclusion

CI/CD pipeline security means protecting the entire path that brings software changes into runtime environments. A trustworthy pipeline controls change sources and workflows, isolates runners, restricts permissions and secrets, manages dependencies, produces build provenance evidence, verifies through security gates, and audits every deployment. When these controls are designed end to end, teams can automate releases while knowing exactly which code was built, by which process, under which identity, and why that artifact was permitted to enter the target environment.
