# Risk Assessment Before Running External Components in Jobs with Secrets

In the `DEVSECOPS_PIPELINE_SECURITY` module, CI/CD workflows frequently use third-party actions, plugins, install scripts, packages, container images, and services. These components standardize builds, testing, security scanning, and releases. However, when running in a job holding secrets or credentials, third-party code can operate inside the same context as the job's tokens, environment variables, workspace, filesystem, and network connections. A compromised component or one acting beyond its intended purpose can exfiltrate credentials, alter artifacts, or open paths to deployment systems.

Therefore, before running an external component in a job with secrets, teams must evaluate **component origin and integrity**, **permissions provided by the job**, **data the component can read/write**, **network behavior**, **transitive dependencies**, and **auditability**. Popularity, high usage counts, or version pinning do not automatically prove an action is safe. Usage decisions must rely on evidence proportionate to the job's sensitivity.

## 1. Identifying External Components and Execution Context

A "third-party component" is not merely an action invoked by a `uses` line. Any code or service not directly controlled by the team and loaded, executed, or trusted by the pipeline can introduce supply chain risk.

| Component Type | Examples | Boundaries to Evaluate |
|---|---|---|
| CI action/plugin | Marketplace actions, Jenkins plugins, task extensions | Executed code, token permissions, inputs/outputs, dependencies, and version updates |
| Reusable workflow | Workflows reused from another repository | Caller/callee workflows, passed permissions, secret mapping, and referenced revision |
| Install script | `curl`-downloaded scripts, package bootstrappers, shell/PowerShell installers | Download source, integrity, executed commands, and process privileges |
| Package/tool | npm, pip, Maven, NuGet packages, CLI binaries | Registry, maintainers, transitive dependencies, install hooks, and checksums |
| Container image | Image scanners, build tools, deploy helpers | Image digest, base image, entrypoint, user, capabilities, and mounts |
| Git submodule/source checkout | Secondary repositories or fetched build code | Repository owner, commit, access rights, and invoked scripts |
| SaaS/API service | Hosted scanners, release services, artifact brokers | Outbound data, OAuth/App permissions, retention, and trust boundaries |
| Runner extension | Agent helpers, credential providers, cache plugins | Host privileges, processes, workspace, tokens, and network |

Before evaluating, pinpoint exactly which component will run, in which job, on which runner, upon which trigger event, and with which credentials. An action running in a secret-free test job carries different risk than the exact same action running in a publish job with registry write permissions or a deploy job with production access.

Do not evaluate a component in isolation from the workflow. Inspect the full call chain: workflow loads action, action calls script, script fetches package, package runs install hook, and child processes inherit environment variables. A component may not directly read secrets in its primary source code yet still access them via process environments or credential helpers enabled in the job.

## 2. Inventorying Permissions and Data Exposed by the Job

The risk of an external component depends on the privileges available in the job. Before reviewing the component, inventory the execution context.

| Job Resource | Questions to Answer | Risk Examples |
|---|---|---|
| Secrets/environment variables | Which secrets enter the job and which steps can read them? | Action reads registry tokens or API keys |
| CI tokens | Does the token have read/write permissions on repositories, packages, or releases? | Plugin uses write token to alter repository |
| Workload identity | Can the job request OIDC tokens or assume roles? | Action obtains short-lived cloud credentials |
| Filesystem/workspace | Which directories and credential files can the component read/write? | Script reads config files or overwrites artifacts |
| Cache/outputs | Can the component write data read by other trusted jobs? | Poisoning caches or cross-job outputs |
| Network | Can it reach registries, metadata services, internal APIs, or the internet? | Sending secrets externally or downloading extra payloads |
| Process/runner | Can it spawn processes, access sockets, service accounts, or host interfaces? | Abusing container sockets or host credentials on runners |
| Artifacts | Can it modify binaries, images, SBOMs, provenance, or signing inputs? | Swapping artifacts before signing/release |
| Logs | Can it log inputs, environments, requests/responses, or debug traces? | Leaking tokens into logs or reports |

Distinguish declared workflow permissions from actual runner privileges. A job with `contents: read` might still run on a machine holding static credentials or broad network access. Conversely, a job with `id-token: write` allows steps in that job to request OIDC tokens per platform rules; the role granted by the target service also depends on trust policies. Evaluate the entire access path, not a single permission field.

## 3. Verifying Origin and Vendor Identity

A trusted download source is the first step, not sufficient on its own. Determine who maintains the component, who holds release permissions, whether the source repository is protected, and whether the release process is auditable.

Questions to ask:

- Which official repository, registry, or marketplace does the component come from?
- Who is the vendor or maintainer? Can their identity and repository control be verified?
- Does the repository have active maintenance, review processes, and clear release history?
- Are there security advisories, vulnerability handling policies, and contact channels?
- Do releases provide signatures, checksums, provenance, or attestations for verification?
- Have there been recent ownership, maintainer, namespace, or package transfers?
- Does the vendor collect telemetry or transmit data to external services?
- Can an audited copy be downloaded and stored in an internal registry?

Do not treat download counts, stars, or popularity as standalone proof. Popular packages can still suffer maintainer account hijacking, malicious version releases, or compromised dependencies. Conversely, a less popular component may be suitable if its origin, source code, release process, and permission scope are well-verified.

For SaaS services, also evaluate outbound data payloads, processing/storage locations, retention periods, vendor staff access, data deletion capabilities, and OAuth/App authorization revocation mechanisms. Do not send source code, logs, or secrets to external services without valid business justification and proper approval.

## 4. Pinning Versions and Verifying Integrity

Pinning ensures pipelines run the exact reviewed code, reducing the risk of tags or labels shifting silently. However, pinning only identifies the version; it does not prove the version lacks vulnerabilities or malicious intent.

Preferences by component type:

| Component | Pinning Method | Additional Evidence |
|---|---|---|
| GitHub Action | Full commit SHA, not just moving tags | Source review, release notes, provenance/attestations if available |
| Reusable workflow | Managed commit SHA or immutable ref | Workflow review, caller/callee permissions, and secret mapping |
| Container image | Digest `sha256:...` | Image signature, provenance, SBOM, and scan results |
| Package | Specific version and lockfile; checksums where supported | Registry origin, package signature/provenance, and dependency tree |
| Binary/installer | Verified version and checksum/signature | Download origin, signer identity, and build provenance |
| URL script | Revision/commit or immutable artifact | Content inspection before execution; checksum/signature verification |

Example referencing an action by commit SHA:

```yaml
steps:
  - name: Run approved scanner
    uses: vendor/security-scan@<FULL_COMMIT_SHA_REVIEWED>
```

`<FULL_COMMIT_SHA_REVIEWED>` is a placeholder, not a value to copy into workflows. Replace it with the full SHA of an inspected commit. Record version, origin, review date, and approver in dependency records or pull requests.

For packages, maintain reviewed lockfiles and bar installs from unpermitted registries. For images, use digests instead of tags like `latest`. For install scripts, avoid running URL-fetched contents directly without inspection. When signatures/provenance are absent, apply compensating controls such as source review, independent checksums, and storing approved copies.

## 5. Reviewing Code and Runtime Behavior

When components have public or inspectable source code, focus reviews on areas capable of leaking data or escalating privileges.

Areas to examine:

- Reading environment variables, secrets, config files, and credential helpers.
- Accessing CI tokens, OIDC endpoints, metadata services, or runner sockets.
- Sending data over the network, telemetry endpoints, or unexplained domains.
- Downloading and executing subsequent code at runtime.
- Altering `PATH`, shell profiles, Git configs, credential stores, or trust stores.
- Writing files outside the workspace or modifying artifacts, caches, or job outputs.
- Running commands as root/admin or requesting special capabilities.
- Executing install scripts, lifecycle hooks, post-actions, or background processes.
- Handling untrusted inputs in shells, templates, SQL, or system commands.
- Logging requests/responses, command lines, or sensitive data.

Reviews must cover both primary code and transitive dependencies. An action with short source code that installs unpinned packages or calls scripts from another URL can push most risk into the dependency chain. For closed components where source cannot be inspected, demand alternative evidence such as certifications, behavioral documentation, signatures, SBOMs, independent assessments, and data controls.

Manual line-by-line reading is not always necessary in every case. Supplement with scanners, static analysis, dependency reviews, and sandboxing. However, automated results never replace privilege decisions: even code with zero known findings should not receive unnecessary secrets.

## 6. Evaluating Transitive Dependencies and Installation Chains

A component can pull in many other dependencies, where an indirect package can execute code during installation or runtime. Know the full dependency tree, registry sources, versions, and lifecycle hooks.

Controls:

1. Maintain lockfiles and review dependency changes.
2. Freeze both direct and indirect versions when supported by the ecosystem.
3. Use approved registries or policy-enforced internal proxies.
4. Verify package checksums/signatures and provenance where available.
5. Scan for vulnerabilities, malware, and licenses per organizational policy.
6. Inspect install scripts, postinstall hooks, and package manager plugins.
7. Monitor maintainers, publish permissions, and namespace shifts for critical packages.
8. Generate SBOMs or dependency inventories for toolchains and artifacts.

Avoid running unpinned install commands in jobs holding secrets—such as downloading the latest script and executing it immediately. If a component needs bootstrapped dependencies, build a pre-audited image or bundle and use that fixed version in release pipelines.

## 7. Evaluating Permissions Requested by the Component

External components must receive only permissions matching their tasks. A source-scanning action normally only needs to read the repository and write reports. It does not need to write source code, create release tags, publish packages, or deploy to production.

| Component Purpose | Potentially Needed Permissions | Permissions to Consider Denying |
|---|---|---|
| Checkout source | Read repository | Write repository, branch administration |
| Static analysis | Read source, write job report | Read release secrets, publish artifacts |
| Dependency scanner | Read lockfiles/package metadata and scanned artifacts | Write registry, delete packages |
| Container scanner | Read image by digest, write scan results | Push replacement images, edit release tags |
| Release helper | Read verified artifacts, write target registry | Read unrelated secrets, deploy production |
| Deployment action | Read digest, call target environment API | Write source, sign artifacts, or administer entire cloud |
| Signing client | Request signing service for verified digest | Read raw private keys, arbitrarily sign anything |

If an action demands broader permissions than its expected function, ask the vendor why and seek ways to narrow them. If they cannot be narrowed, consider alternatives or run it in a separate secret-free job, passing only verified results to the privileged job.

## 8. Isolating External Components from Secrets

The safest principle is keeping unnecessary third-party code out of jobs that hold secrets. When an external component must run in a credentialed job, minimize exposure of credentials and sensitive data.

Design patterns:

- Separate check/scan jobs from publish or deploy jobs.
- Jobs running third-party actions receive only read tokens or no tokens if unnecessary.
- Scope secrets strictly to the steps/jobs requiring them; never place secrets workflow-wide if many steps do not need them.
- Do not let untrusted actions run before or after secret-using steps in the same job if they share environments or workspaces.
- Use ephemeral runners, clean workspaces, and partitioned caches.
- Restrict egress to required endpoints only.
- Do not attach production roles or `id-token: write` to jobs running plugins that do not need federation.
- Avoid passing secrets via outputs, artifacts, caches, or command-line arguments.
- Use short-lived, narrow-scoped credentials and revoke upon completion.

On many CI platforms, steps within the same job share resources such as the workspace and environment. Thus, step separation is not a strong enough boundary to protect secrets from a malicious step. When isolation is needed, split into separate jobs/runners and transfer only verified non-sensitive data.

### Example: Separating Scan Jobs from Publish Jobs

```yaml
name: third-party-component-boundary

on:
  push:
    branches: [main]

permissions: {}

jobs:
  scan:
    runs-on: ubuntu-24.04
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Run approved scanner
        uses: vendor/security-scan@<APPROVED_FULL_COMMIT_SHA>
        with:
          output: scan-report.json
      - name: Upload report
        uses: actions/upload-artifact@<APPROVED_FULL_COMMIT_SHA>
        with:
          name: scan-report
          path: scan-report.json

  publish:
    needs: scan
    runs-on: ubuntu-24.04
    if: github.ref == 'refs/heads/main'
    environment: release
    permissions:
      contents: read
      packages: write
      id-token: write
    steps:
      - uses: actions/checkout@<APPROVED_FULL_COMMIT_SHA>
        with:
          persist-credentials: false
      - name: Verify source and scan result
        run: ./ci/verify-release-evidence.sh
      - name: Obtain scoped identity and publish
        run: ./ci/publish-with-workload-identity.sh
```

SHAs in this example are placeholders and must be replaced with full reviewed commit SHAs. This is an illustrative GitHub Actions setup; the `release` environment, branch protection, OIDC trust policy, and registry permissions must be configured separately. The `scan` job holds only source read permissions and receives no release secrets. The `publish` job holds package write permissions and requests an OIDC token, so it should run only on trusted revisions and avoid invoking unreviewed third-party actions in the same job.

Report artifacts passed between jobs are untrusted inputs requiring verification. The publish job must verify run ID, repository, commit SHA, digest, and scan status; do not treat filenames or `scan` job success as sufficient evidence. If the scanner is a mandatory gate, validate results against defined schemas and policy thresholds before publishing.

## 9. Controlling Component Inputs and Outputs

Third-party components can receive inputs from pull requests, branch names, issues/comments, webhooks, config files, or environment variables. Inputs must be validated against schemas and allowlists before entering shells, templates, or APIs.

Never interpolate untrusted data directly into shell commands. Pass via environment variables or typed inputs, then validate format and semantics. Do not assume an action handles injection safely unless explicitly documented.

Outputs must also be controlled:

- Identify which fields are data and which can alter workflow conditions.
- Never use outputs produced by untrusted components to pick roles, environments, or target registries without validation.
- Prevent outputs from containing secrets or credentials.
- Verify reports, artifacts, and digests before other jobs consume them.
- Restrict cache and artifact write permissions; partition storage by trust level.
- Record the component version and run ID that produced outputs.

A scanner may return exit status `success` while producing an incomplete report, wrong schema, or results for a different commit. Gates must verify exit codes, report completeness, scanned revision, and policy thresholds.

## 10. Assessing Networking and Outbound Data

Third-party components may call external endpoints to fetch dependencies, verify licenses, send telemetry, or upload results to SaaS platforms. In jobs holding secrets, broad network access increases exfiltration risk.

Before permitting execution, determine:

- Domains/IPs and services the component needs to reach.
- Outbound data payloads: source code, package metadata, logs, reports, tokens, or environment metadata.
- Whether default telemetry or crash reporting exists.
- Whether telemetry can be disabled or outbound data restricted.
- Whether TLS and certificate validation are properly enabled.
- Whether internal endpoints, cloud metadata services, or sensitive registries exist that runners do not need to access.
- Whether proxies/egress policies exist to constrain connections.

Do not grant secret-holding runners unrestricted internet access when jobs only need specific registries/APIs. Use egress proxies or firewall allowlists per runner group. However, design allowlists around actual domains/IPs and update under control; do not expand them casually whenever an action asks for another endpoint.

For SaaS scanners, transmitting source code or artifacts creates data and intellectual property risks. Verify terms, data retention, processing regions, access controls, and data deletion mechanisms. If compliance with data classification cannot be proven, use internal scanners or run on secret-free runners.

## 11. Evidence and Acceptance Criteria

Component acceptance decisions should rely on archivable, reviewable evidence. An evaluation matrix helps teams document approval rationale, constraints, and accountable owners.

| Criterion | Evidence to Collect | Outcomes to Record |
|---|---|---|
| Origin | Official repository/registry, maintainers, ownership | Verifiable / unverifiable |
| Integrity | Commit SHA, digest, checksum, signature | Immutable identifier and verification method |
| Maintenance | Release history, security policy, advisories | Actively maintained, EOL risk, or unclear |
| Code and dependencies | Source review, SBOM, lockfile, scans | Findings, notable dependencies, and exceptions |
| Permissions | Token scope, secret access, filesystem, network | Least privilege and unnecessary permissions |
| Data behavior | Inputs/outputs, telemetry, logs, data retention | Data read, written, and transmitted |
| Isolation | Runner, job boundary, cache, and network policy | How access to secrets and other jobs is blocked |
| Auditability | Version, owner, approval, run ID, artifact evidence | Traceable and revocable |

Use a three-tier decision scale:

- **Accept:** origin and version verified; permissions appropriate; data behavior clear; no findings above thresholds; owner and update plan established.
- **Conditional accept:** remaining risks controlled via isolation, low privileges, restricted egress, no secret exposure, or explicit exception deadline.
- **Reject:** unverifiable origin, inappropriate permission demands, opaque data transmission, unaddressed critical vulnerabilities, or inability to isolate from sensitive credentials.

Never accept solely because it is "needed to make the build pass". If a component requires broader permissions than its task, seek alternatives, build the minimal needed logic internally, or decouple it from jobs holding secrets.

## 12. Pre-Onboarding Inspection and Approval

Review processes can follow these steps:

1. **Capture request:** who proposed it, what is its purpose, and which jobs need it?
2. **Classify data:** do jobs hold secrets, write tokens, OIDC, customer data, or production access?
3. **Verify origin:** inspect repository/registry, maintainers, and release channels.
4. **Pin version:** choose specific commit SHA, digest, or package version/lockfile.
5. **Assess code and dependencies:** review permissions, network, install hooks, telemetry, and transitive dependencies.
6. **Assess job permissions:** determine accessible tokens, secrets, filesystems, caches, networks, and resources.
7. **Isolated trial:** run on ephemeral runners with synthetic data and no real secrets; observe network, files, and processes if needed.
8. **Define usage conditions:** which jobs/events/refs/environments may invoke the component?
9. **Approve:** technical and security owners approve according to risk level; record exceptions.
10. **Post-adoption monitoring:** track advisories, new releases, maintainer shifts, permission changes, and anomalous behavior.

For high-privilege or widely used components, require independent review and approval from platform/security teams. For version changes, repeat evaluation appropriately; never blindly trust every new release of a previously approved component.

## 13. Managing Updates, Revocation, and Incident Response

Approving one version does not grant permanent approval. Maintainers can change, packages can transfer ownership, new dependencies can introduce vulnerabilities, and an action can alter behavior in the next release.

Maintain:

- An inventory of external components, versions, digests/commits, origins, and owners.
- Intended purpose, permitted workflows/jobs, and granted permissions.
- SBOMs or dependency trees for critical components.
- Last review date, exceptions, and next review deadline.
- Channels tracking vendor advisories, releases, and incidents.
- Workflows for pinning new versions, testing, approving, and promoting.

When a component is found compromised or critically vulnerable:

1. Stop invoking the affected version or lock secret-holding jobs if needed.
2. Identify repositories, workflows, run IDs, and runners that executed the component.
3. Revoke/rotate potentially accessed credentials.
4. Inspect audit logs across registries, cloud, secret managers, and deployment targets.
5. Identify artifacts, caches, reports, or images created during the exposure window.
6. Revoke suspected artifacts or tags; rebuild from verified sources and versions.
7. Update dependency pins/policies and re-test the execution path.
8. Document blast radius, evidence, owners, and recovery decisions.

If an action had access to secrets across multiple repositories, incident response must cover the entire installation and privilege scope, not just the first repository where it was discovered. Audit prior runs and determine which credentials may have been exposed.

## 14. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Pinning only version tags | Tags can be repointed to different code | Pin commit SHAs or immutable digests |
| Assuming popular actions are safe | Fails to assess ownership, dependencies, or actual behavior | Collect origin evidence, review, and scope permissions |
| Running external actions in jobs with secrets | Actions can access job credentials | Split jobs or remove secrets from the context |
| Reviewing only the primary action | Transitive dependencies or installers can run different code | Inspect dependency trees, lockfiles, and install hooks |
| Permitting broad network egress | Components can exfiltrate data to unexpected endpoints | Allowlist endpoints and monitor egress |
| Using `curl \| sh` in release jobs | Runs dynamic payloads with job permissions | Pin artifacts, verify signatures/checksums, and review first |
| Sharing caches between untrusted and release jobs | Cache or input poisoning | Partition caches and verify contents |
| Treating steps as isolation boundaries | Malicious steps access shared workspace/environment | Separate jobs/runners and pass only verified data |
| Trusting reports solely because action returns success | Reports may be incomplete, wrong revision, or forged | Validate schema, run ID, commit, digest, and policy |
| Lacking a revocation process | Compromised components keep running in pipelines | Maintain inventory, owners, and rapid disable capability |

## 15. Checklist for Evaluating External Components in Secret-Holding Jobs

- [ ] Exact action/plugin/script/package/image/service and consuming jobs identified.
- [ ] Secrets, CI tokens, OIDC, filesystem, caches, network, and artifacts accessible to the job identified.
- [ ] Source repository/registry, maintainers, ownership, and release workflow verified.
- [ ] Commit SHA, digest, or immutable version pinned; checksums/signatures/provenance verified when available.
- [ ] Code, install hooks, child processes, telemetry, and transitive dependencies reviewed.
- [ ] Inputs/outputs and ability to write caches, artifacts, logs, or alter environments assessed.
- [ ] Token and role permissions scoped; unnecessary privileges denied.
- [ ] Secrets or OIDC withheld from jobs running untrusted external code.
- [ ] External components decoupled from publish/deploy jobs unless sharing credentials is strictly required.
- [ ] Ephemeral runners, clean workspaces, and restricted egress enforced.
- [ ] Tested in isolated environments with synthetic data before using real credentials.
- [ ] Owner, approval, version record, SBOM/evidence, and review cadence established.
- [ ] Mechanisms exist to disable components, revoke credentials, and trace affected artifacts.

External components should run in jobs with secrets only when teams understand their origin, code and dependencies, data scope, execution privileges, and network behavior. Whenever those conditions cannot be proven, strip secrets from the job, isolate the component onto a separate runner, or choose an alternative. The most critical boundary is ensuring untrusted code cannot leverage credentials merely because it sits next to a release step in the same pipeline.
